"""Bounded read-only UnityFS and SerializedFile v22 adapter for ATTT."""
from contextlib import contextmanager
import io
import json
import struct
import zlib

MIB = 1024 * 1024


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


class Reader:
    def __init__(self, stream):
        self.stream = stream

    def take(self, n):
        require(0 <= n <= 128*MIB, "longueur hors limites")
        data = self.stream.read(n)
        require(len(data) == n, "flux tronqué")
        return data

    def unpack(self, fmt):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))

    def cstring(self):
        buf = bytearray()
        while len(buf) < 4096:
            c = self.take(1)
            if c == b"\0":
                return buf.decode()
            buf.extend(c)
        raise ValueError("chaîne non terminée")

    def align(self, boundary):
        self.take(-self.stream.tell() % boundary)

    def array(self):
        return self.take(self.unpack("<I")[0])


def decompress(src, size, flags):
    kind = flags & 63
    require(size <= 64*MIB, "bloc Unity trop grand")
    if kind == 0:
        require(size == len(src), "taille de bloc brut")
        return src
    require(kind in (2, 3), f"compression Unity inconnue {kind}")
    out = bytearray()
    pos = 0

    def length(n):
        nonlocal pos
        if n == 15:
            while True:
                byte = src[pos]
                pos += 1
                n += byte
                if byte != 255:
                    break
        return n

    while pos < len(src):
        token = src[pos]
        pos += 1
        count = length(token >> 4)
        end = pos + count
        if end > len(src) or len(out) + end - pos > size:
            raise ValueError("littéraux LZ4 invalides")
        out.extend(src[pos:end])
        if end == len(src):
            break
        distance = src[end] | (src[end+1] << 8)
        pos = end + 2
        n = length(token & 15) + 4
        if not 0 < distance <= len(out) or len(out) + n > size:
            raise ValueError("référence LZ4 invalide")
        start = len(out) - distance
        if n <= distance:
            out.extend(out[start:start+n])
        else:
            out.extend((out[start:] * ((n+distance-1)//distance))[:n])
    require(len(out) == size, "longueur LZ4 divergente")
    return out


@contextmanager
def bundle(path):
    with path.open("rb") as stream:
        r = Reader(stream)
        require(r.cstring() == "UnityFS" and r.unpack(">I")[0] in (7, 8), "UnityFS non reconnu")
        r.cstring()
        engine = r.cstring()
        total, packed, raw, flags = r.unpack(">QIII")
        require(total == path.stat().st_size, "taille UnityFS incohérente")
        r.align(16)
        start = stream.tell()
        if flags & 128:
            stream.seek(total-packed)
        info = Reader(io.BytesIO(decompress(r.take(packed), raw, flags)))
        if flags & 128:
            stream.seek(start)
        if flags & 512:
            r.align(16)
        info.take(16)
        count, = info.unpack(">I")
        require(0 < count <= 500000, "table de blocs invalide")
        blocks = [info.unpack(">IIH") for _ in range(count)]
        length = sum(b[0] for b in blocks)
        require(length <= 32*1024*MIB, "taille décompressée excessive")
        require(stream.tell()+sum(b[1] for b in blocks) == total-(packed if flags & 128 else 0),
                "fin des blocs incohérente")
        nodes = []
        for _ in range(info.unpack(">I")[0]):
            offset, size, kind = info.unpack(">QQI")
            require(offset+size <= length, "fichier interne hors limites")
            nodes.append((offset, size, kind, info.cstring()))
        yield engine, nodes, length, (decompress(r.take(p), n, f) for n, p, f in blocks)


def crc(path):
    value = 0
    with bundle(path) as (_, _, _, chunks):
        for chunk in chunks:
            value = zlib.crc32(chunk, value)
    return value


def object_table(data):
    r = Reader(io.BytesIO(data))
    r.take(8)
    require(r.unpack(">I")[0] == 22, "SerializedFile version inconnue")
    r.take(4)
    require(r.take(1) == b"\0", "ordre des octets inconnu")
    r.take(3)
    metadata, size, start, _ = r.unpack(">IQQQ")
    require(size == len(data) and 48+metadata <= start <= size, "en-tête SerializedFile")
    r.cstring()
    _, tree, count = r.unpack("<iBI")
    types = []
    for _ in range(count):
        cls, _, _ = r.unpack("<iBh")
        types.append(cls)
        r.take(32 if cls == 114 else 16)
        if tree:
            nodes, strings = r.unpack("<II")
            r.take(nodes*32+strings)
            r.take(r.unpack("<I")[0]*4)
    seen = set()
    for _ in range(r.unpack("<I")[0]):
        r.align(4)
        pid, offset, n, idx = r.unpack("<qQII")
        require(pid not in seen and start+offset+n <= size and idx < len(types),
                "objet Unity invalide ou dupliqué")
        seen.add(pid)
        yield r.stream.tell()-24, pid, types[idx], start+offset, n
    require(r.stream.tell() <= start, "table des objets hors limites")


def objects(data):
    for _, _, cls, offset, n in object_table(data):
        if cls == 114:
            obj = Reader(io.BytesIO(data[offset:offset+n]))
            obj.take(28)
            name = obj.array().decode()
            obj.align(4)
            yield name, obj


def payloads(path):
    result = {}
    with bundle(path) as (_, nodes, length, chunks):
        require(length <= 96*MIB, "contenu à analyser trop volumineux")
        data = b"".join(chunks)
    for offset, size, kind, _ in nodes:
        if not kind & 4:
            continue
        for name, obj in objects(data[offset:offset+size]):
            if name == "GameConfig":
                raw = obj.array()
            elif name.startswith("CountriesState_"):
                obj.take(4)
                gz = zlib.decompressobj(31)
                raw = gz.decompress(obj.array(), 32*MIB)
                require(gz.eof and not gz.unused_data, "gzip incomplet, multiple ou trop grand")
            else:
                continue
            require(name not in result, f"objet répété {name}")
            result[name] = json.loads(raw)
    return result
