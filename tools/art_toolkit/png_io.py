"""Pure-Python stdlib RGBA PNG reader/writer and pixel composition helpers."""

import struct
import zlib
from pathlib import Path

PNG_SIG = b"\x89PNG\r\n\x1a\n"
_READ_CACHE: dict[str, tuple[int, int, bytearray]] = {}


def clear_cache() -> None:
    _READ_CACHE.clear()


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter(raw: bytes, width: int, height: int, bpp: int) -> bytearray:
    stride = width * bpp
    out = bytearray(height * stride)
    pos = 0
    for y in range(height):
        flt = raw[pos]
        pos += 1
        row_start = y * stride
        prev_start = (y - 1) * stride
        if flt == 0:
            out[row_start : row_start + stride] = raw[pos : pos + stride]
        elif flt == 1:
            for x in range(bpp):
                out[row_start + x] = raw[pos + x]
            for x in range(bpp, stride):
                out[row_start + x] = (raw[pos + x] + out[row_start + x - bpp]) & 0xFF
        elif flt == 2:
            if y == 0:
                out[row_start : row_start + stride] = raw[pos : pos + stride]
            else:
                for x in range(stride):
                    out[row_start + x] = (raw[pos + x] + out[prev_start + x]) & 0xFF
        elif flt == 3:
            for x in range(stride):
                a = out[row_start + x - bpp] if x >= bpp else 0
                b = out[prev_start + x] if y > 0 else 0
                out[row_start + x] = (raw[pos + x] + ((a + b) >> 1)) & 0xFF
        elif flt == 4:
            for x in range(stride):
                a = out[row_start + x - bpp] if x >= bpp else 0
                b = out[prev_start + x] if y > 0 else 0
                c = out[prev_start + x - bpp] if (y > 0 and x >= bpp) else 0
                out[row_start + x] = (raw[pos + x] + _paeth(a, b, c)) & 0xFF
        else:
            raise ValueError(f"Unsupported PNG filter type: {flt}")
        pos += stride
    return out


def read_png(path: str | Path) -> tuple[int, int, bytearray]:
    """Read an 8-bit non-interlaced PNG into (width, height, rgba_bytearray)."""
    p = Path(path).resolve()
    key = str(p)
    st = p.stat()
    cached = _READ_CACHE.get(key)
    if cached is not None and cached[0] >= 0:
        return cached
    data = p.read_bytes()
    if data[:8] != PNG_SIG:
        raise ValueError(f"Not a PNG file: {path}")
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat = bytearray()
    plte = b""
    trns = b""
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _comp, _flt, interlace = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            plte = chunk
        elif ctype == b"tRNS":
            trns = chunk
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if bit_depth != 8 or interlace != 0:
        raise ValueError(f"Unsupported PNG format (depth={bit_depth}, interlace={interlace}): {path}")
    bpp_map = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    if color_type not in bpp_map:
        raise ValueError(f"Unsupported PNG color type {color_type}: {path}")
    bpp = bpp_map[color_type]
    raw = zlib.decompress(bytes(idat))
    pixels = _unfilter(raw, width, height, bpp)
    if color_type == 6:
        _READ_CACHE[key] = (width, height, pixels)
        return width, height, pixels
    rgba = bytearray(width * height * 4)
    if color_type == 2:
        for i in range(width * height):
            rgba[i * 4 : i * 4 + 3] = pixels[i * 3 : i * 3 + 3]
            rgba[i * 4 + 3] = 255
    elif color_type == 4:
        for i in range(width * height):
            g, a = pixels[i * 2], pixels[i * 2 + 1]
            rgba[i * 4 : i * 4 + 4] = bytes((g, g, g, a))
    elif color_type == 0:
        for i in range(width * height):
            g = pixels[i]
            rgba[i * 4 : i * 4 + 4] = bytes((g, g, g, 255))
    elif color_type == 3:
        for i in range(width * height):
            idx = pixels[i]
            r, g, b = plte[idx * 3 : idx * 3 + 3]
            a = trns[idx] if idx < len(trns) else 255
            rgba[i * 4 : i * 4 + 4] = bytes((r, g, b, a))
    _READ_CACHE[key] = (width, height, rgba)
    return width, height, rgba


def _chunk(ctype: bytes, body: bytes) -> bytes:
    crc = zlib.crc32(ctype + body) & 0xFFFFFFFF
    return struct.pack(">I", len(body)) + ctype + body + struct.pack(">I", crc)


def write_png(path: str | Path, width: int, height: int, rgba: bytes | bytearray) -> None:
    """Write an 8-bit RGBA PNG using standard zlib compression (filter 0)."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    stride = width * 4
    raw = bytearray((stride + 1) * height)
    for y in range(height):
        dst = y * (stride + 1)
        src = y * stride
        raw[dst] = 0
        raw[dst + 1 : dst + 1 + stride] = rgba[src : src + stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    data = PNG_SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + _chunk(b"IEND", b"")
    out_path.write_bytes(data)


def make_canvas(width: int, height: int, color: tuple[int, int, int, int] = (0, 0, 0, 0)) -> bytearray:
    buf = bytearray(width * height * 4)
    if color != (0, 0, 0, 0):
        px = bytes(color)
        for i in range(0, len(buf), 4):
            buf[i : i + 4] = px
    return buf


def crop(width: int, height: int, rgba: bytes | bytearray, x: int, y: int, cw: int, ch: int) -> bytearray:
    out = bytearray(cw * ch * 4)
    for ry in range(ch):
        sy = y + ry
        if sy < 0 or sy >= height:
            continue
        for rx in range(cw):
            sx = x + rx
            if sx < 0 or sx >= width:
                continue
            si = (sy * width + sx) * 4
            di = (ry * cw + rx) * 4
            out[di : di + 4] = rgba[si : si + 4]
    return out


def scale_nn(width: int, height: int, rgba: bytes | bytearray, k: int) -> tuple[int, int, bytearray]:
    """Nearest-neighbor integer scaling (never fractional)."""
    nw, nh = width * k, height * k
    out = bytearray(nw * nh * 4)
    for y in range(height):
        for x in range(width):
            si = (y * width + x) * 4
            px = rgba[si : si + 4]
            for dy in range(k):
                base = ((y * k + dy) * nw + x * k) * 4
                for dx in range(k):
                    di = base + dx * 4
                    out[di : di + 4] = px
    return nw, nh, out


def composite(
    dst_w: int,
    dst_h: int,
    dst: bytearray,
    src_w: int,
    src_h: int,
    src: bytes | bytearray,
    dx: int = 0,
    dy: int = 0,
) -> None:
    """Alpha-over composite src onto dst at integer offset (dx, dy)."""
    for sy in range(src_h):
        ty = dy + sy
        if ty < 0 or ty >= dst_h:
            continue
        for sx in range(src_w):
            tx = dx + sx
            if tx < 0 or tx >= dst_w:
                continue
            si = (sy * src_w + sx) * 4
            sa = src[si + 3]
            if sa == 0:
                continue
            di = (ty * dst_w + tx) * 4
            if sa == 255 or dst[di + 3] == 0:
                dst[di : di + 4] = src[si : si + 4]
            else:
                inv = 255 - sa
                da = dst[di + 3]
                oa = sa + (da * inv) // 255
                for c in range(3):
                    dst[di + c] = (src[si + c] * sa + dst[di + c] * da * inv // 255) // max(oa, 1)
                dst[di + 3] = oa


def bbox_opaque(width: int, height: int, rgba: bytes | bytearray, alpha_min: int = 1) -> tuple[int, int, int, int] | None:
    """Return inclusive (x0, y0, x1, y1) bounding box of opaque pixels, or None if empty."""
    x0, y0, x1, y1 = width, height, -1, -1
    for y in range(height):
        row = y * width * 4
        for x in range(width):
            if rgba[row + x * 4 + 3] >= alpha_min:
                if x < x0:
                    x0 = x
                if x > x1:
                    x1 = x
                if y < y0:
                    y0 = y
                if y > y1:
                    y1 = y
    if x1 < 0:
        return None
    return (x0, y0, x1, y1)


def set_pixel(w: int, h: int, buf: bytearray, x: int, y: int, rgba: tuple[int, int, int, int]) -> None:
    if 0 <= x < w and 0 <= y < h:
        i = (y * w + x) * 4
        buf[i : i + 4] = bytes(rgba)
