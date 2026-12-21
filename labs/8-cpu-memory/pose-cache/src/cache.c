/* Real first-fit/LRU pose cache. 32-byte blocks, 16-byte inline header.
 * Fixed arena 0x5800..0x5FFF, bypass 0x6002..0x6401, parameters at 0x5400.
 * All global state is explicitly reset; no C runtime is required.
 */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef void (*Decoder)(void);
#define P ((volatile u16 *)0x5400)
#define NONE 65535u
#define H(n) ((Header *)(0x5800u+((u16)(n)<<5)))
typedef struct {
    u16 key,units,previous,next,bytes,reserved0,reserved1,reserved2;
} Header;
extern void decode_fixed_asm(void);

u8 pc_owners[64];
u16 pc_head,pc_tail,pc_budget,pc_used,pc_peak;
u16 pc_hits,pc_misses,pc_evictions,pc_bypasses,pc_status,pc_header_size;
u16 pc_hand;

static void decode_to(u16 address)
{
    *(volatile u32 *)0x540E=(u32)address;
    if(P[11]) ((Decoder)0x6500)();
    else decode_fixed_asm();
}

void cache_reset(void)
{
    u16 i;
    for(i=0;i<64;++i) pc_owners[i]=255;
    pc_head=NONE;pc_tail=NONE;
    pc_budget=(u16)(P[10]>>5);if(pc_budget>64) pc_budget=64;
    pc_used=0;pc_peak=0;pc_hits=0;pc_misses=0;pc_evictions=0;pc_bypasses=0;pc_status=0;
    pc_header_size=sizeof(Header);
    pc_hand=0;
}

/* Baseline uses the same decoder dispatcher, bypass buffer and API shape. */
u16 baseline_get(void)
{
    if(P[6]==0) return 0;
    decode_to(0x6002);
    return 0x6002;
}

static u16 find_free(u16 need)
{
    u16 i,run;
    run=0;
    for(i=0;i<pc_budget;++i) {
        if(pc_owners[i]==255) ++run; else run=0;
        if(run>=need) return (u16)(i+1-need);
    }
    return NONE;
}

static void evict_tail(void)
{
    Header *h;
    u16 index,i,previous,units;
    index=pc_tail;h=H(index);units=h->units;previous=h->previous;
    for(i=0;i<units;++i) pc_owners[index+i]=255;
    pc_used=(u16)(pc_used-units);
    if(previous!=NONE) H(previous)->next=NONE;else pc_head=NONE;
    pc_tail=previous;++pc_evictions;
}

u16 cache_get(void)
{
    u16 index,key,bytes,need,i,previous,next;
    Header *h;
    bytes=(u16)(P[6]<<4);key=P[9];
    if(bytes==0) { pc_status=3;return 0; }
    for(index=pc_head;index!=NONE;index=H(index)->next) {
        h=H(index);
        if(h->key==key && h->bytes==bytes) {
            if(index!=pc_head) {
                previous=h->previous;next=h->next;
                H(previous)->next=next;
                if(next!=NONE) H(next)->previous=previous;else pc_tail=previous;
                h->previous=NONE;h->next=pc_head;H(pc_head)->previous=index;pc_head=index;
            }
            ++pc_hits;pc_status=1;
            return (u16)(0x5810u+(index<<5));
        }
    }
    ++pc_misses;
    need=(u16)((bytes+16+31)>>5);
    if(need>pc_budget) {
        ++pc_bypasses;pc_status=2;decode_to(0x6002);return 0x6002;
    }
    index=find_free(need);
    while(index==NONE) { evict_tail();index=find_free(need); }
    for(i=0;i<need;++i) pc_owners[index+i]=(u8)index;
    h=H(index);h->key=key;h->units=need;h->bytes=bytes;
    h->previous=NONE;h->next=pc_head;h->reserved0=0;h->reserved1=0;h->reserved2=0;
    if(pc_head!=NONE) H(pc_head)->previous=index;else pc_tail=index;
    pc_head=index;pc_used=(u16)(pc_used+need);
    if(pc_used>pc_peak) pc_peak=pc_used;
    pc_status=0;
    index=(u16)(0x5810u+(index<<5));decode_to(index);return index;
}

/* Fixed 256-byte slots: header16 + payload240. Oversized poses bypass.
 * Policy P[12]=0: fully-associative lookup, FIFO replacement.
 * Policy P[12]=1: direct-mapped canonical ID, one candidate, no lookup loop.
 */
void slot_reset(void)
{
    u16 i,slots;
    cache_reset();slots=(u16)(pc_budget>>3);
    for(i=0;i<slots;++i) {
        H(i<<3)->key=0;H(i<<3)->bytes=0;
    }
}

u16 slot_get(void)
{
    u16 slots,index,key,bytes,i;
    Header *h;
    bytes=(u16)(P[6]<<4);key=P[9];slots=(u16)(pc_budget>>3);
    if(bytes==0) { pc_status=3;return 0; }
    if(bytes>240 || slots==0) {
        ++pc_misses;++pc_bypasses;pc_status=2;decode_to(0x6002);return 0x6002;
    }
    if(P[12]) {
        index=(u16)(key&(slots-1));h=H(index<<3);
        if(h->key==key && h->bytes==bytes) {
            ++pc_hits;pc_status=1;return (u16)(0x5810u+(index<<8));
        }
    } else {
        for(i=0;i<slots;++i) {
            h=H(i<<3);
            if(h->key==key && h->bytes==bytes) {
                ++pc_hits;pc_status=1;return (u16)(0x5810u+(i<<8));
            }
        }
        index=pc_hand;pc_hand=(u16)((pc_hand+1)&(slots-1));h=H(index<<3);
    }
    ++pc_misses;
    if(h->key) ++pc_evictions;
    else {
        pc_used+=8;
        if(pc_used>pc_peak) pc_peak=pc_used;
    }
    h->key=key;h->bytes=bytes;
    pc_status=0;index=(u16)(0x5810u+(index<<8));decode_to(index);return index;
}
