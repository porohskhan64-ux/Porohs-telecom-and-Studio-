/* SPDX-License-Identifier: GPL-2.0 */
#ifndef ZLT_NOR_GUARD_H
#define ZLT_NOR_GUARD_H
#define ZLT_NOR_BYTES 0x200000u
#define ZLT_NOR_SECTOR 4096u
#define ZLT_NOR_PAGE 256u
static inline int zlt_id_ok(const unsigned char *a, const unsigned char *b)
{
    return a && b && a[0]==0xc8 && a[1]==0x40 && a[2]==0x15 &&
        b[0]==a[0] && b[1]==a[1] && b[2]==a[2];
}
static inline int zlt_range_ok(unsigned long addr, unsigned long len)
{
    return len && addr < ZLT_NOR_BYTES && len <= ZLT_NOR_BYTES - addr;
}
static inline int zlt_erase_ok(unsigned long addr, unsigned long len)
{
    return zlt_range_ok(addr,len) && !(addr % ZLT_NOR_SECTOR) &&
        !(len % ZLT_NOR_SECTOR);
}
static inline int zlt_write_ok(int isolated_confirmed, int id_matches,
    int write_enabled, unsigned long addr, unsigned long len)
{
    return isolated_confirmed && id_matches && write_enabled &&
        zlt_range_ok(addr,len);
}
#endif
