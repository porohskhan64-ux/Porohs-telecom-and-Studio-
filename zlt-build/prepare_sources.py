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
    # Read-only, explicit external target mode. No auto-probe, NAND unlock,
    # quad enable, profile spoofing, or destructive HTTP handlers.
    replacements.update({
        'int zx_flash_set_profile(u32 size_mb)': '''int zx_flash_set_profile(u32 size_mb)
{
    u8 a[3]={0}, b[3]={0};
    g_flash.initialized=1;
    g_flash.type=FLASH_TYPE_UNKNOWN;
    g_flash.total_size=0;
    g_use_quad=0;
    if (size_mb != 2)
        return -EPERM;
    spifc_hwinit();
    spifc_set_cs_mode(0); /* upstream hardware CS GPIO93, NOT verified on ZLT PCB */
    spifc_set_clock(7);
    nor_reset_controller();
    if (nor_read_id(a,0,3) || nor_read_id(b,0,3) || !zlt_id_ok(a,b)) {
        snprintf(g_flash_probe_diag,sizeof(g_flash_probe_diag),
            "Probe rejected: %02x %02x %02x / %02x %02x %02x",a[0],a[1],a[2],b[0],b[1],b[2]);
        return -ENODEV;
    }
    g_flash.type=FLASH_TYPE_NOR;
    g_flash.manuf_id=a[0];
    g_flash.chip_id=(a[1]<<8)|a[2];
    g_flash.total_size=ZLT_NOR_BYTES;
    g_flash.page_size=ZLT_NOR_PAGE;
    g_flash.erase_size=ZLT_NOR_SECTOR;
    g_flash.block_count=ZLT_NOR_BYTES/ZLT_NOR_SECTOR;
    snprintf(g_flash.model,sizeof(g_flash.model),"GD25Q16 2MiB read-only");
    snprintf(g_quad_reason,sizeof(g_quad_reason),"Single SPI; no status writes");
    snprintf(g_flash_probe_diag,sizeof(g_flash_probe_diag),
        "C8 40 15 twice; SPIFC VER=0x%08x; read-only",spifc_read(SFC_VER_REG));
    return 0;
}''',
        'int zx_flash_read(u32 addr, void *buf, size_t len)': '''int zx_flash_read(u32 addr, void *buf, size_t len)
{
    u8 a[3]={0}, b[3]={0};
    if (!buf || !zlt_range_ok(addr,len))
        return -EINVAL;
    if (g_flash.type != FLASH_TYPE_NOR || g_flash.total_size != ZLT_NOR_BYTES)
        return -EPERM;
    if (nor_read_id(a,0,3) || nor_read_id(b,0,3) || !zlt_id_ok(a,b)) {
        g_flash.type=FLASH_TYPE_UNKNOWN;
        g_flash.total_size=0;
        snprintf(g_flash_probe_diag,sizeof(g_flash_probe_diag),"Target disappeared or ID changed; probe again");
        return -ENODEV;
    }
    return nor_read_data(addr,buf,len);
}''',
        'int zx_flash_get_part_count(void)': 'int zx_flash_get_part_count(void) { return g_flash.type == FLASH_TYPE_NOR && g_flash.total_size == ZLT_NOR_BYTES ? 1 : 0; }',
        'int zx_flash_get_partition_info(u32 idx, char *name, u32 *offset, u32 *size)': '''int zx_flash_get_partition_info(u32 idx, char *name, u32 *offset, u32 *size)
{
    if (idx || g_flash.type != FLASH_TYPE_NOR || g_flash.total_size != ZLT_NOR_BYTES)
        return -ENODEV;
    if (name) strcpy(name,"full");
    if (offset) *offset=0;
    if (size) *size=ZLT_NOR_BYTES;
    return 0;
}'''
    })
    # Explicit write-capable candidate; never auto-arm.
    replacements['int zx_flash_erase(u32 addr, size_t len)']='''int zx_flash_erase(u32 addr, size_t len)
{
    u8 check[64];
    u32 end, pos, j;
    if (!zlt_write_armed || !zlt_erase_ok(addr,len)) return -EPERM;
    if (g_flash.type != FLASH_TYPE_NOR || g_flash.total_size != ZLT_NOR_BYTES) return -ENODEV;
    end=addr+len;
    for (;addr<end;addr+=ZLT_NOR_SECTOR) {
        if (zx_flash_read(addr,check,sizeof(check)) ||
            nor_erase_sector(addr,NOR_CMD_SE_4K)) goto fail;
        for (pos=0;pos<ZLT_NOR_SECTOR;pos+=sizeof(check)) {
            if (nor_read_data(addr+pos,check,sizeof(check))) goto fail;
            for (j=0;j<sizeof(check);j++) if (check[j]!=0xff) goto fail;
        }
        zx_flash_poll();
        schedule();
    }
    return 0;
fail:
    zlt_write_armed=0;
    snprintf(g_last_flash_error,sizeof(g_last_flash_error),"Erase or blank check failed");
    return -EIO;
}'''
    replacements['int zx_flash_write(u32 addr, const void *buf, size_t len)']='''int zx_flash_write(u32 addr, const void *buf, size_t len)
{
    const u8 *src=buf;
    u8 check[256];
    u32 n,j;
    if (!zlt_write_armed || !buf || !zlt_range_ok(addr,len)) return -EPERM;
    while (len) {
        n=ZLT_NOR_PAGE-(addr % ZLT_NOR_PAGE);
        if (n>len) n=len;
        if (zx_flash_read(addr,check,n)) goto fail;
        for (j=0;j<n;j++) if ((check[j]&src[j])!=src[j]) goto fail;
        if (nor_write_page(addr,src,n) || nor_read_data(addr,check,n) ||
            memcmp(check,src,n)) goto fail;
        addr+=n; src+=n; len-=n;
        zx_flash_poll(); schedule();
    }
    return 0;
fail:
    zlt_write_armed=0;
    snprintf(g_last_flash_error,sizeof(g_last_flash_error),"Program or page verify failed");
    return -EIO;
}'''
    replacements['int zx_flash_write_slice(const void *data, size_t total, failsafe_fw_t fw,']='''int zx_flash_write_slice(const void *data, size_t total, failsafe_fw_t fw,
        const char *custom_part, u32 offset, u32 len, int op,
        u32 *erase_ms, u32 *write_ms)
{
    int ret;
    ulong t;
    (void)custom_part;
    if (!zlt_write_armed || fw!=FW_TYPE_FULL || total!=ZLT_NOR_BYTES ||
        !zlt_range_ok(offset,len)) return -EPERM;
    if (op==ZX_FLASH_OP_ERASE) {
        t=get_timer(0); ret=zx_flash_erase(offset,len);
        if (erase_ms) *erase_ms=get_timer(t);
        return ret;
    }
    if (op!=ZX_FLASH_OP_WRITE || !data) return -EINVAL;
    t=get_timer(0); ret=zx_flash_write(offset,(const u8 *)data+offset,len);
    if (write_ms) *write_ms=get_timer(t);
    if (ret || offset+len==total) zlt_write_armed=0;
    return ret;
}'''
    replacements['int zx_flash_set_profile(u32 size_mb)']=replacements['int zx_flash_set_profile(u32 size_mb)'].replace('g_flash.initialized=1;','zlt_write_armed=0;\n    g_flash.initialized=1;').replace('if (size_mb != 2)','if (size_mb != 2 && size_mb != 3)').replace('return 0;\n}', 'zlt_write_armed=(size_mb==3);\n    return 0;\n}').replace('2MiB read-only','2MiB external').replace('read-only",spifc_read','external",spifc_read')
    replacements['int zx_flash_read(u32 addr, void *buf, size_t len)']=replacements['int zx_flash_read(u32 addr, void *buf, size_t len)'].replace('g_flash.type=FLASH_TYPE_UNKNOWN;', 'zlt_write_armed=0;\n        g_flash.type=FLASH_TYPE_UNKNOWN;')
    s=replace(s,'static int g_use_quad = 0;', 'static int g_use_quad = 0;\nstatic int zlt_write_armed;')
    for sig,body in replacements.items(): s=function(s,sig,body)
    s=replace(s,'#include "zx_flash.h"','#include "zx_flash.h"\n#include "zlt_nor_guard.h"')
    s=replace(s,'spifc_setup(NOR_CMD_FAST_READ, addr, 3, 1, 1, 0, chunk);','spifc_setup(NOR_CMD_READ, addr, 3, 0, 1, 0, chunk);')
    p.write_bytes(s.encode())
    (p.parent/'zlt_nor_guard.h').write_bytes((pathlib.Path(__file__).parent/'zlt_nor_guard.h').read_bytes())
    p,s=load('uboot/failsafe/failsafe.c','e914d5833b7c02f3d733e41cf2a555428f383d5c')
    s=function(s,'static void set_flash_profile_handler(enum httpd_uri_handler_status status,','''static void set_flash_profile_handler(enum httpd_uri_handler_status status,
                                     struct httpd_request *request,
                                     struct httpd_response *response)
{
    int ret;
    if (status != HTTP_CB_NEW) return;
    ret=-EPERM;
    if (request->query && !strcmp(request->query,"size=2&confirm=isolated_gpio93")) ret=zx_flash_set_profile(2);
    if (request->query && !strcmp(request->query,"size=2&confirm=isolated_gpio93_levelshift_backup_write")) ret=zx_flash_set_profile(3);
    response->status=HTTP_RESP_STD;
    response->info.code=ret ? 400 : 200;
    response->info.connection_close=1;
    response->info.content_type="text/plain";
    response->data=ret ? "Probe refused or ID mismatch" : "External GD25Q16 detected; explicit mode selected";
    response->size=strlen(response->data);
}''')
    for uri,handler in [('/flash_chunk','flash_chunk_handler'),('/set_bootargs','set_bootargs_handler'),
                        ('/reboot','reboot_handler'),('/memtest','memtest_handler')]:
        line='\thttpd_register_uri_handler(inst, "'+uri+'", &'+handler+', NULL);'
        s=replace(s,line,'\t/* ZLT read-only: '+uri+' disabled */')
    p.write_bytes(s.encode())
elif sys.argv[1]=='check-image': check_image(root)
else: raise ValueError('unknown mode')
print('Offline preparation/check PASS; not a hardware test')
