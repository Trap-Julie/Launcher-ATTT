"""A/B experiment. Only permute complete 24-byte entries, never payloads."""
from bisect import bisect_left
import json
from pathlib import Path
import struct
import sys
import zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from attt import unity, public, catalog
from attt.workspace import LOCAL, LOGS, HISTORY, save

VARIANTS = {"IRN":"cb02087374e90eb4","CUB":"40129cf15fac5c85",
            "IRN-CUB":"23c0ba16f6b1ca70","IRN-CUB-preload":"1dfdac0747b33bd0",
            "six":"32fc5bfa9fe6c484","twenty-one":"5c19bfb7bde52730"}


def align(data):
    return data+bytes(-len(data)%16)


def plain(data, nodes, engine):
    # Same raw envelope for A and B. Files remain confined to the lab.
    info = bytes(16)+struct.pack(">IIIHI",1,len(data),len(data),0,len(nodes))
    for pos,n,kind,name in nodes:
        info += struct.pack(">QQI",pos,n,kind)+name.encode()+b"\0"
    header = b"UnityFS\0"+struct.pack(">I",8)+b"5.x.x\0"+engine.encode()+b"\0"
    total = len(align(header+bytes(20)))+len(info)+len(data)
    return align(header+struct.pack(">QIII",total,len(info),len(info),64))+info+data


def misses(ids):
    return [str(k) for k in ids if (i:=bisect_left(ids,k))==len(ids) or ids[i]!=k]


def read(path):
    with unity.bundle(path) as (engine,nodes,_,chunks):
        return engine,nodes,b"".join(chunks)


def experiment(path, target):
    engine,nodes,data = read(path)
    off,size,kind,_ = nodes[0]
    unity.require(off==0 and kind & 4,"Structure d’atlas inattendue")
    rows = list(unity.object_table(data[:size]))
    ids = [row[1] for row in rows]
    begin,end = rows[0][0],rows[-1][0]+24
    unity.require(end-begin==24*len(rows),"Table non contiguë")
    sorted_rows = sorted(rows,key=lambda x:x[1])
    table = b"".join(data[pos:pos+24] for pos,*_ in sorted_rows)
    fixed = data[:begin]+table+data[end:]
    for variant,content in (("A",data),("B",fixed)):
        file = target/(variant+".bundle")
        save(file,plain(content,nodes,engine),LOCAL)
        engine2,nodes2,raw = read(file)
        unity.require((engine2,nodes2,raw)==(engine,nodes,content),"Relecture divergente")
    after = list(unity.object_table(fixed[:size]))
    unity.require([r[1:] for r in after]==[r[1:] for r in sorted_rows],"Objet déplacé")
    unity.require(fixed[:begin]==data[:begin] and fixed[end:]==data[end:],"Changement hors table")
    def hashes(raw,entries):
        return {k:public.digest(raw[start:start+n]) for _,k,_,start,n in entries}
    unity.require(hashes(data,rows)==hashes(fixed,after),"Contenu d’objet modifié")
    return dict(source=catalog.sha(path), objects=len(ids), inversions=sum(x>y for x,y in zip(ids,ids[1:])),
                missing_before=misses(ids), missing_after=misses([r[1] for r in after]),
                table=[begin,end], object_payloads_identical=True,
                resources_equal=data[size:]==fixed[size:], visual_result=None,
                A=catalog.sha(target/"A.bundle"), B=catalog.sha(target/"B.bundle"))


def run():
    inventory = public.decode((ROOT/"private/inventory.json").read_bytes())["files"]
    result = {}
    with zipfile.ZipFile(HISTORY) as archive:
        for name,prefix in VARIANTS.items():
            src = next(k for k,v in inventory.items() if v["archived"] and v["sha256"].startswith(prefix))
            folder = LOCAL/"atlas"/name
            path = folder/"source.bundle"
            save(path,archive.read(src),LOCAL)
            unity.require(catalog.sha(path)==inventory[src]["sha256"],"Témoin non conforme")
            row = experiment(path,folder)
            result[name] = row
            print(name,row["objects"],len(row["missing_before"]),len(row["missing_after"]),flush=True)
    save(LOGS/"atlas-ab.json",result,LOGS)


if __name__=="__main__":
    run()
