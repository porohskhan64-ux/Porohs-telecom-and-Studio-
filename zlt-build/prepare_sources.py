#!/usr/bin/env python3
"""Build-only source preparation; no device access. Refuse unaudited file revisions."""
import hashlib, pathlib, re, sys
root=pathlib.Path(sys.argv[2])
def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def load(rel,sha):
    p=root/rel; raw=p.read_bytes()
    # Windows Git may check out LF blobs as CRLF. Accept only if the
    # normalized bytes match the exact previously audited Git blob.
    if blob(raw)!=sha:
        normalized=raw.replace(b'\r\n',b'\n')
        if blob(normalized)!=sha: raise ValueError("Upstream blob changed: "+rel)
        raw=normalized
    return p,raw.decode('utf-8')
def replace(s,a,b):
    if s.count(a)!=1: raise ValueError("Unexpected source pattern: "+a)
    return s.replace(a,b)
def edit(rel,sha,a,b):
    p,s=load(rel,sha); p.write_bytes(replace(s,a,b).encode())
def function(s,sig,body):
    pat=r'^'+re.escape(sig)+r'[^\n]*\n(?:[^\n]*\n)*?^\{\n[\s\S]*?^\}(?=\n|$)'
    out,n=re.subn(pat,lambda _:body,s,flags=re.M)
    if n!=1: raise ValueError("Unexpected function: "+sig)
    return out
def check_image(p):
    size=p.stat().st_size
    if not 0<size<=0x22000000-0x21df0000: raise ValueError("Stage2 outside candidate image window")
if sys.argv[1]=='loader':
    edit('loader/src/main.rs','7dadb5a5e04e8f6b97890add8f6f83b582b6bb34','const STAGE2_BASE: u32 = 0x27ef0000;','const STAGE2_BASE: u32 = 0x21df0000;')
elif sys.argv[1]=='uboot':
    edit('uboot/configs/zx297520v3_defconfig','278abdc21ef755a7e1708b09797a9344c0558d99','CONFIG_SYS_LOAD_ADDR=0x25000000','CONFIG_SYS_LOAD_ADDR=0x22000000')
    edit('uboot/arch/arm/dts/zx297520v3.dtsi','245bbb8ca88b1c44ecb0c0d35738998c4fba5dd6','reg = <0x20000000 0x8000000>;','reg = <0x20000000 0x4000000>;')
    edit('uboot/arch/arm/mach-zx/init.c','ee4aace3c90e344fda8e74682abc5aaf94a7c569','get_ram_size((void *)gd->ram_base, SZ_128M)','get_ram_size((void *)gd->ram_base, SZ_64M)')
    p,s=load('uboot/failsafe/zx_flash.c','9e074beb84867ca015c692f8d2ff12265c5e6b41')
    # Deliberately disable all probing until physical chip select and voltage are known.
    replacements={
        'int zx_flash_init(void)': 'int zx_flash_init(void) { g_flash.initialized = 1; g_flash.type = FLASH_TYPE_UNKNOWN; g_flash.total_size = 0; g_use_quad = 0; snprintf(g_flash_probe_diag, sizeof(g_flash_probe_diag), "CS not verified; probe disabled"); return -ENODEV; }',
        'int zx_flash_set_profile(u32 size_mb)': 'int zx_flash_set_profile(u32 size_mb) { (void)size_mb; return -EPERM; }',
        'int zx_flash_read(u32 addr, void *buf, size_t len)': 'int zx_flash_read(u32 addr, void *buf, size_t len) { (void)addr; (void)buf; (void)len; return -EPERM; }',
        'int zx_flash_erase(u32 addr, size_t len)': 'int zx_flash_erase(u32 addr, size_t len) { (void)addr; (void)len; return -EPERM; }',
        'int zx_flash_write(u32 addr, const void *buf, size_t len)': 'int zx_flash_write(u32 addr, const void *buf, size_t len) { (void)addr; (void)buf; (void)len; return -EPERM; }',
        'int zx_flash_get_part_count(void)': 'int zx_flash_get_part_count(void) { return 0; }',
        'int zx_flash_has_partition_table(void)': 'int zx_flash_has_partition_table(void) { return 0; }',
        'int zx_flash_get_partition_info(u32 idx, char *name, u32 *offset, u32 *size)': 'int zx_flash_get_partition_info(u32 idx, char *name, u32 *offset, u32 *size) { (void)idx; (void)name; (void)offset; (void)size; return -ENODEV; }',
        'int zx_flash_write_slice(const void *data, size_t total, failsafe_fw_t fw,': 'int zx_flash_write_slice(const void *data, size_t total, failsafe_fw_t fw, const char *custom_part, u32 offset, u32 len, int op, u32 *erase_ms, u32 *write_ms) { (void)data; (void)total; (void)fw; (void)custom_part; (void)offset; (void)len; (void)op; (void)erase_ms; (void)write_ms; return -EPERM; }',
        'int zx_flash_write_image(const void *data, size_t size, failsafe_fw_t fw, const char *custom_part)': 'int zx_flash_write_image(const void *data, size_t size, failsafe_fw_t fw, const char *custom_part) { (void)data; (void)size; (void)fw; (void)custom_part; return -EPERM; }'
    }
    for sig,body in replacements.items(): s=function(s,sig,body)
    p.write_bytes(s.encode())
elif sys.argv[1]=='check-image': check_image(root)
else: raise ValueError('unknown mode')
print('Offline preparation/check PASS; not a hardware test')
