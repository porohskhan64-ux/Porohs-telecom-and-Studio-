#include <assert.h>
#include <stdio.h>
#include "zlt_nor_guard.h"
int main(void) {
 unsigned char gd[]={0xc8,0x40,0x15}, nand[]={0xc8,0xd0,0x00}, bad[]={0xff,0xff,0xff};
 assert(zlt_id_ok(gd,gd)); assert(!zlt_id_ok(gd,nand)); assert(!zlt_id_ok(nand,nand));
 assert(!zlt_id_ok(bad,bad)); assert(!zlt_id_ok(0,gd));
 assert(zlt_range_ok(0,ZLT_NOR_BYTES)); assert(zlt_range_ok(ZLT_NOR_BYTES-1,1));
 assert(!zlt_range_ok(ZLT_NOR_BYTES,1)); assert(!zlt_range_ok(0,0));
 assert(!zlt_range_ok(1,ZLT_NOR_BYTES)); assert(!zlt_range_ok(~0UL,2));
 assert(!zlt_range_ok(1,~0UL)); assert(zlt_erase_ok(0,4096));
 assert(zlt_erase_ok(0,ZLT_NOR_BYTES)); assert(!zlt_erase_ok(1,4096));
 assert(!zlt_erase_ok(0,4095)); assert(!zlt_erase_ok(ZLT_NOR_BYTES-4096,8192));
 assert(!zlt_write_ok(0,1,1,0,256)); assert(!zlt_write_ok(1,0,1,0,256));
 assert(!zlt_write_ok(1,1,0,0,256)); assert(zlt_write_ok(1,1,1,0,256));
 assert(!zlt_write_ok(1,1,1,ZLT_NOR_BYTES,256));
 puts("22 guard assertions PASS (host software only)"); return 0;
}
