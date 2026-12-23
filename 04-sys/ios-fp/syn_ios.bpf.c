// syn_ios.bpf.c — rewrite outbound TCP SYNs to the iOS-cellular fingerprint.
//
// Target (JA4T/p0f observed iPhone cellular):
//   window 65535, wscale 6, MSS 1400,
//   options: mss,nop,ws,nop,nop,ts,sok,eol  (kinds 2,1,3,1,1,8,4,0)
//
// Only pure SYNs (SYN set, ACK clear, no payload, unfragmented) are
// touched; everything else returns immediately. clsact egress.
#include <linux/bpf.h>
#include <linux/pkt_cls.h>
#include <bpf/bpf_helpers.h>
#include <bpf/bpf_endian.h>

#define FLAG_RECSUM 1 /* BPF_F_RECOMPUTE_CHECKSUM */

static __always_inline int fix_ip_csum(struct __sk_buff *skb, __u32 ip_off, __u32 ihl)
{
	__u16 buf[30]; /* up to 60 bytes of IP header+options */
	__u32 i, sum = 0;
	__u16 out;

	if (ihl > sizeof(buf))
		return -1;
	if (bpf_skb_load_bytes(skb, ip_off, buf, ihl) < 0)
		return -1;
	buf[5] = 0; /* checksum field at bytes 10-11 */
	for (i = 0; i < ihl / 2; i++)
		sum += buf[i];
	sum = (sum & 0xffff) + (sum >> 16);
	sum = (sum & 0xffff) + (sum >> 16);
	out = ~sum;
	return bpf_skb_store_bytes(skb, ip_off + 10, &out, 2, 0);
}

SEC("classifier")
int syn_ios(struct __sk_buff *skb)
{
	__u8 iph[20], tcph[20], opt[40], nopt[24], eth[14];
	__u32 ip_off = 14, tcp_off, ihl, doff, optlen, i, p; /* clsact egress: skb->data = ethernet */
	__u16 ip_tot, new_tot;
	__s32 delta;
	__u8 ver_ihl, proto, frag_hi, frag_lo, b12, b13, k, l;
	__u16 mss = 1460;
	__u8 ws = 0, has_ts = 0;
	__u32 tsval = 0;
	__u16 w16;
	__u8 tsb[4];

	if (bpf_skb_load_bytes(skb, 0, eth, 14) < 0)
		return TC_ACT_OK;
	if (eth[12] != 0x08 || eth[13] != 0x00) /* ethertype IPv4 only */
		return TC_ACT_OK;
	if (bpf_skb_load_bytes(skb, ip_off, iph, 20) < 0)
		return TC_ACT_OK;
	ver_ihl = iph[0];
	if ((ver_ihl >> 4) != 4)
		return TC_ACT_OK;
	proto = iph[9];
	if (proto != 6) /* TCP */
		return TC_ACT_OK;
	frag_hi = iph[6]; frag_lo = iph[7];
	/* skip fragments: mask MF(0x2000)+offset(0x1fff); DF(0x4000) is fine */
	if ((((frag_hi << 8) | frag_lo) & 0x3fff) != 0)
		return TC_ACT_OK;

	ihl = (ver_ihl & 0x0f) * 4;
	if (ihl < 20)
		return TC_ACT_OK;
	ip_tot = ((__u16)iph[2] << 8) | iph[3];
	if (ip_tot < ihl + 20)
		return TC_ACT_OK;

	tcp_off = ip_off + ihl;
	if (bpf_skb_load_bytes(skb, tcp_off, tcph, 20) < 0)
		return TC_ACT_OK;

	doff = (tcph[12] >> 4) * 4;
	b13 = tcph[13];
	/* pure SYN only, no payload, sane header size */
	if (!(b13 & 0x02) || (b13 & 0x10))
		return TC_ACT_OK;
	if (doff < 20 || doff > 60 || ip_tot != ihl + doff)
		return TC_ACT_OK;

	/* harvest existing option values */
	optlen = doff - 20;
	if (optlen > sizeof(opt))
		return TC_ACT_OK;
	if (optlen && bpf_skb_load_bytes(skb, tcp_off + 20, opt, optlen) < 0)
		return TC_ACT_OK;
	i = 0;
	while (i < optlen) {
		k = opt[i];
		if (k == 0)
			break;
		if (k == 1) { i++; continue; }
		if (i + 1 >= optlen)
			break;
		l = opt[i + 1];
		if (l < 2 || i + l > optlen)
			break;
		if (k == 2 && l == 4)
			mss = ((__u16)opt[i + 2] << 8) | opt[i + 3];
		else if (k == 3 && l == 3)
			ws = opt[i + 2];
		else if (k == 8 && l == 10) {
			has_ts = 1;
			tsval = ((__u32)opt[i + 2] << 24) | ((__u32)opt[i + 3] << 16) |
				((__u32)opt[i + 4] << 8) | opt[i + 5];
		}
		i += l;
	}
	(void)mss; (void)ws;
	if (!has_ts)
		tsval = (__u32)(bpf_ktime_get_ns() / 1000000);

	/* iOS layout: mss(1400),nop,ws(6),nop,nop,ts,sok,eol = 23B + 1 pad = 24B */
	for (i = 0; i < sizeof(nopt); i++)
		nopt[i] = 0;
	p = 0;
	nopt[p++] = 2; nopt[p++] = 4;
	nopt[p++] = 1400 >> 8; nopt[p++] = 1400 & 0xff;
	nopt[p++] = 1;
	nopt[p++] = 3; nopt[p++] = 3; nopt[p++] = 6;
	nopt[p++] = 1; nopt[p++] = 1;
	nopt[p++] = 8; nopt[p++] = 10;
	nopt[p++] = (tsval >> 24) & 0xff; nopt[p++] = (tsval >> 16) & 0xff;
	nopt[p++] = (tsval >> 8) & 0xff;  nopt[p++] = tsval & 0xff;
	nopt[p++] = 0; nopt[p++] = 0; nopt[p++] = 0; nopt[p++] = 0;
	nopt[p++] = 4; nopt[p++] = 2;
	nopt[p++] = 0;

	new_tot = ihl + 44;
	delta = (__s32)new_tot - (__s32)ip_tot;
	if (delta && bpf_skb_change_tail(skb, skb->len + delta, 0) < 0)
		return TC_ACT_OK;

	/* TCP byte12: keep low nibble (res), set data-offset nibble to 11 */
	b12 = (tcph[12] & 0x0f) | 0xb0;
	bpf_skb_store_bytes(skb, tcp_off + 12, &b12, 1, FLAG_RECSUM);
	/* window = 65535 */
	w16 = bpf_htons(65535);
	bpf_skb_store_bytes(skb, tcp_off + 14, &w16, 2, FLAG_RECSUM);
	/* options */
	bpf_skb_store_bytes(skb, tcp_off + 20, nopt, sizeof(nopt), FLAG_RECSUM);
	/* IP total length */
	w16 = bpf_htons(new_tot);
	bpf_skb_store_bytes(skb, ip_off + 2, &w16, 2, 0);
	/* IP header checksum */
	fix_ip_csum(skb, ip_off, ihl);

	return TC_ACT_OK;
}

char _license[] SEC("license") = "GPL";
