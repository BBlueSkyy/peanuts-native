#include "../hle_movie_probe.h"
#include <assert.h>
#include <string.h>
int main(void) {
    uint8_t a[64*48*3/2]; md_nv12_ranges r; memset(a,0xee,sizeof a);
    for(int y=0;y<32;y++) memset(a+y*64,16,32);
    for(int y=0;y<16;y++) for(int x=0;x<32;x+=2) {a[64*48+y*64+x]=128; a[64*48+y*64+x+1]=128;}
    assert(md_probe_nv12(a,sizeof a,32,32,64,48,&r));
    assert(r.lo[0]==16 && r.hi[0]==16 && r.lo[1]==128 && r.hi[1]==128 && r.lo[2]==128 && r.hi[2]==128);
    a[0]=235; a[64*48]=240; a[64*48+1]=32;
    assert(md_probe_nv12(a,sizeof a,32,32,64,48,&r));
    assert(r.lo[0]==16 && r.hi[0]==235 && r.lo[1]==128 && r.hi[1]==240 && r.lo[2]==32 && r.hi[2]==128);
    assert(!md_probe_nv12(a,64*48+64*16-1,32,32,64,48,&r));
    assert(!md_probe_nv12(a,sizeof a,33,32,64,48,&r));
    assert(!md_probe_nv12(a,sizeof a,32,32,16,48,&r));
    assert(!md_probe_nv12(a,sizeof a,32,32,64,16,&r));
    assert(!md_probe_nv12(0,sizeof a,32,32,64,48,&r));
    return 0;
}
