"""NRE1: frequent 16-bit rows in a byte dictionary, 0xFF + literal for others.

A u16 offset per TILE permits independent random pose/tile decoding. All metadata
and offsets are counted in file sizes. No bit reservoir on the console.
"""
import collections
import struct
import zlib

HEADER=struct.Struct('<4sBBHIIII')
MAGIC=b'NRE1'


def encode(raw):
    if not raw or len(raw)%16:raise ValueError('whole nonempty tiles required')
    words=struct.unpack('<%dH'%(len(raw)//2),raw)
    counts=collections.Counter(words)
    # Equal-frequency rows use numeric order for deterministic output.
    common=[w for w,n in sorted(counts.items(),key=lambda p:(-p[1],p[0]))[:255] if n>1]
    lookup={w:i for i,w in enumerate(common)}
    offsets=[];tokens=bytearray()
    for i,w in enumerate(words):
        if i%8==0:offsets.append(len(tokens))
        if w in lookup:tokens.append(lookup[w])
        else:tokens.append(255);tokens+=struct.pack('<H',w)
    offsets.append(len(tokens))
    if len(tokens)>65535:raise ValueError('token stream exceeds u16 offset range')
    head=HEADER.pack(MAGIC,1,len(common),0,len(raw)//16,len(tokens),len(raw),zlib.crc32(raw))
    return head+struct.pack('<%dH'%len(common),*common)+struct.pack('<%dH'%len(offsets),*offsets)+tokens


def inspect(blob):
    if len(blob)<HEADER.size:raise ValueError('truncated header')
    magic,version,k,flags,tiles,tokens,raw_size,crc=HEADER.unpack_from(blob)
    if magic!=MAGIC or version!=1 or flags:raise ValueError('format')
    if not tiles or raw_size!=tiles*16 or tokens>65535:raise ValueError('dimensions')
    at=HEADER.size+k*2
    stream=at+(tiles+1)*2
    if len(blob)!=stream+tokens:raise ValueError('archive length')
    offsets=struct.unpack_from('<%dH'%(tiles+1),blob,at)
    if offsets[0]!=0 or offsets[-1]!=tokens:raise ValueError('offset endpoints')
    if any(b<=a or not 8<=b-a<=24 for a,b in zip(offsets,offsets[1:])):raise ValueError('tile offsets')
    return tiles,k,crc,stream,offsets


def decode_slice(blob,first_tile,tile_count):
    tiles,k,crc,stream,offsets=inspect(blob)
    if first_tile<0 or tile_count<0 or first_tile+tile_count>tiles:raise ValueError('slice outside bank')
    result=bytearray()
    for tile in range(first_tile,first_tile+tile_count):
        pos=stream+offsets[tile];end=stream+offsets[tile+1]
        for _ in range(8):
            if pos>=end:raise ValueError('missing row')
            token=blob[pos];pos+=1
            if token==255:
                if pos+2>end:raise ValueError('truncated literal')
                result+=blob[pos:pos+2];pos+=2
            else:
                if token>=k:raise ValueError('dictionary index')
                result+=blob[HEADER.size+2*token:HEADER.size+2*token+2]
        if pos!=end:raise ValueError('extra row data')
    return bytes(result)


def decode(blob):
    tiles,k,crc,stream,offsets=inspect(blob)
    raw=decode_slice(blob,0,tiles)
    if zlib.crc32(raw)!=crc:raise ValueError('CRC mismatch')
    return raw
