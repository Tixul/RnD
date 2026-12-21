"""Build and verify real tile archives; never writes into the source project.

Compares fixed tile dictionaries, packed indices and byte escapes for frequent rows.
All sizes include the archive's 24-byte header. CPU measurements live in rom_probe/.
"""
import argparse
import hashlib
import importlib.util
import json
import re
import struct
import zlib
from collections import Counter
from pathlib import Path
import row_escape

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]   # root of this repository
HEADER=struct.Struct('<4sBBHIIII')
MAGIC=b'NTD1'


def pack_indices(indices,bits):
    out=bytearray();acc=0;available=0
    for index in indices:
        assert 0<=index<(1<<bits)
        acc|=index<<available;available+=bits
        while available>=8:
            out.append(acc&255);acc>>=8;available-=8
    if available:out.append(acc&255)
    return bytes(out)


def index_at(stream,bits,index):
    bit=index*bits;byte=bit//8;shift=bit%8
    size=(shift+bits+7)//8
    return (int.from_bytes(stream[byte:byte+size],'little')>>shift)&((1<<bits)-1)


def encode(raw,codec):
    if codec==4:return row_escape.encode(raw)
    stride=2 if codec==3 else 16
    units=[raw[i:i+stride] for i in range(0,len(raw),stride)]
    dictionary=[];lookup={};indices=[]
    for unit in units:
        if unit not in lookup:lookup[unit]=len(dictionary);dictionary.append(unit)
        indices.append(lookup[unit])
    bits=max(1,(len(dictionary)-1).bit_length())
    if codec==1:bits=8 if len(dictionary)<=256 else 16
    assert bits<=16
    head=HEADER.pack(MAGIC,codec,bits,0,len(units),len(dictionary),len(raw),zlib.crc32(raw))
    return head+b''.join(dictionary)+pack_indices(indices,bits)


def inspect(blob):
    if blob.startswith(row_escape.MAGIC):
        tiles,k,crc,stream,offsets=row_escape.inspect(blob)
        return 4,8,tiles*8,k,tiles*16,crc,2,stream
    if len(blob)<HEADER.size:raise ValueError('truncated header')
    magic,codec,bits,flags,count,unique,raw_size,crc=HEADER.unpack_from(blob)
    if magic!=MAGIC or codec not in (1,2,3) or flags:raise ValueError('format')
    if not 1<=bits<=16 or not 1<=unique<=1<<bits:raise ValueError('indices')
    if codec==1 and bits not in (8,16):raise ValueError('fixed width')
    stride=2 if codec==3 else 16
    if count*stride!=raw_size or raw_size%16:raise ValueError('decoded length')
    if unique>count:raise ValueError('dictionary larger than input')
    offset=HEADER.size+unique*stride
    if len(blob)!=offset+(count*bits+7)//8:raise ValueError('archive length')
    return codec,bits,count,unique,raw_size,crc,stride,offset


def decode_slice(blob,first_tile,tile_count):
    if blob.startswith(row_escape.MAGIC):return row_escape.decode_slice(blob,first_tile,tile_count)
    codec,bits,count,unique,raw_size,crc,stride,offset=inspect(blob)
    first=first_tile*(8 if codec==3 else 1)
    length=tile_count*(8 if codec==3 else 1)
    if first<0 or length<0 or first+length>count:raise ValueError('slice outside bank')
    stream=blob[offset:];out=bytearray()
    for position in range(first,first+length):
        index=index_at(stream,bits,position)
        if index>=unique:raise ValueError('invalid dictionary index')
        at=HEADER.size+index*stride
        out+=blob[at:at+stride]
    return bytes(out)


def decode(blob):
    if blob.startswith(row_escape.MAGIC):return row_escape.decode(blob)
    fields=inspect(blob)
    raw=decode_slice(blob,0,fields[4]//16)
    if zlib.crc32(raw)!=fields[5]:raise ValueError('CRC mismatch')
    return raw


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',nargs='?',type=Path,default=REPO/'common/art')
    ap.add_argument('--out',type=Path,default=HERE/'build')
    args=ap.parse_args()
    spec=importlib.util.spec_from_file_location('tile_audit',HERE.parents[1] / '8-cpu-memory/tile-audit/audit.py')
    audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)
    args.out.mkdir(parents=True,exist_ok=True)
    banks=[];frame_checks=0;archives=0;malformed_checks=0
    for path in sorted(args.source.glob('*.c')):
        original=path.read_bytes()
        source=re.sub(r'/\*.*?\*/|//[^\n]*','',original.decode('utf-8-sig',errors='replace'),flags=re.S)
        names=re.findall(r'\bconst\s+u16\s+(\w+)\s*\[\s*\d*\s*\]\s*=\s*\{',source)
        for name in names:
            if not name.endswith(('_tiles','_tuiles')) or 'map' in name.lower():continue
            words=audit.literal_array(source,name)
            assert words is not None and len(words)%8==0,(path,name)
            raw=struct.pack('<%dH'%len(words),*words)
            base=path.stem+'__'+name
            candidates={}
            prefix=name.removesuffix('_tuiles').removesuffix('_tiles')
            starts=audit.literal_array(source,prefix+'_debut')
            counts=audit.literal_array(source,prefix+'_nb')
            if starts is None and counts is None:
                starts=audit.literal_array(source,prefix+'_img_deb')
                counts=audit.literal_array(source,prefix+'_img_nb')
            for codec,label in [(1,'fixed'),(2,'tilebits'),(3,'rowbits'),(4,'escape')]:
                blob=encode(raw,codec)
                assert decode(blob)==raw,(name,label)
                if starts is not None and counts is not None:
                    assert len(starts)==len(counts)
                    for start,count in zip(starts,counts):
                        assert decode_slice(blob,start,count)==raw[start*16:(start+count)*16]
                        frame_checks+=1
                # Last tile and empty endpoint reads exercise independent random access.
                assert decode_slice(blob,len(raw)//16-1,1)==raw[-16:]
                assert decode_slice(blob,len(raw)//16,0)==b''
                changed=bytearray(blob);changed[HEADER.size]^=1
                for damaged in [blob[:12],blob[:-1],blob+b'\0',bytes([0])+blob[1:],bytes(changed)]:
                    try:decode(damaged)
                    except ValueError:malformed_checks+=1
                    else:raise AssertionError((name,'accepted malformed archive'))
                filename=base+'.'+label+'.ntd'
                (args.out/filename).write_bytes(blob)
                fields=inspect(blob)
                candidates[label]=dict(bytes=len(blob),codec=codec,index_bits=fields[1],
                                       dictionary_entries=fields[3],header_bytes=HEADER.size,
                                       file=filename,sha256=hashlib.sha256(blob).hexdigest())
                archives+=1
            fixed_size=min(len(raw),candidates['fixed']['bytes'])
            byte_size=min(fixed_size,candidates['escape']['bytes'])
            best=min(candidates,key=lambda k:candidates[k]['bytes'])
            best_size=min(len(raw),candidates[best]['bytes'])
            if best_size==len(raw):best='raw'
            (args.out/(base+'.raw')).write_bytes(raw)
            banks.append(dict(source=str(path),source_sha256=hashlib.sha256(original).hexdigest(),
                              array=name,raw_bytes=len(raw),raw_sha256=hashlib.sha256(raw).hexdigest(),
                              fixed_selected_bytes=fixed_size,fixed_gain_bytes=len(raw)-fixed_size,
                              byte_selected_bytes=byte_size,byte_gain_bytes=len(raw)-byte_size,
                              smallest_codec=best,smallest_selected_bytes=best_size,
                              smallest_gain_bytes=len(raw)-best_size,candidates=candidates,
                              frame_count=len(starts) if starts is not None else None))
    assert banks
    total={k:sum(b[k] for b in banks) for k in ('raw_bytes','fixed_selected_bytes','fixed_gain_bytes',
                                              'smallest_selected_bytes','smallest_gain_bytes',
                                              'byte_selected_bytes','byte_gain_bytes')}
    report=dict(date='2026-12-06',scope='Actual encoded storage + exact reconstruction; no game integration or CPU timing.',
                banks=banks,totals=total,archive_roundtrips=archives,pose_roundtrips=frame_checks,
                malformed_rejections=malformed_checks,smallest_codecs=dict(Counter(b['smallest_codec'] for b in banks)),
                excluded_costs=['Runtime decoder machine code','Per-bank integration references/manifest',
                                'RAM buffers and runtime cycles','Linker alignment and cartridge padding'],
                note='Each compressed candidate includes its 24-byte header. Raw fallback stores original bytes without header. '
                     'These totals count selected bank payloads, not the size of every experimental file in build/.')
    (args.out/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='banks'},indent=2))
    print('Top gains (raw, simple, smallest):')
    for b in sorted(banks,key=lambda b:b['fixed_gain_bytes'],reverse=True)[:6]:
        print(b['array'],b['raw_bytes'],b['fixed_selected_bytes'],b['smallest_selected_bytes'],b['smallest_codec'])


if __name__=='__main__':main()
