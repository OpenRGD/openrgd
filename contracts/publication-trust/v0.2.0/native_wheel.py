"""Static CPython extension observations. Never import, extract or load a wheel."""
from io import BytesIO
import re
import stat
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED

from packaging.version import Version
from proposal import digest
from wheel_inspection import MAX_FILE, MAX_UNPACKED, need

LIBRARIES = {"ld-linux-x86-64.so.2", "libc.so.6", "libgcc_s.so.1",
             "libpthread.so.0", "libdl.so.2", "librt.so.1"}
FORBIDDEN = {"DT_RPATH", "DT_RUNPATH", "DT_TEXTREL", "DT_AUDIT",
             "DT_DEPAUDIT", "DT_FILTER", "DT_AUXILIARY"}


def read_native(raw, dist, soabi):
    """One regular Python package and one extension. No vendored libraries."""
    files, total = {}, 0
    with ZipFile(BytesIO(raw)) as z:
        need(1 <= len(z.infolist()) <= 16, "NATIVE_COUNT")
        for entry in z.infolist():
            name = entry.filename
            need(name == entry.orig_filename and len(name) <= 240
                 and name.casefold() not in {p.casefold() for p in files}
                 and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
                 and not entry.flag_bits and not entry.is_dir()
                 and entry.compress_type in (ZIP_STORED, ZIP_DEFLATED), "NATIVE_ENTRY")
            total += entry.file_size
            need(entry.file_size <= MAX_FILE and total <= MAX_UNPACKED, "NATIVE_LIMIT")
            data = z.read(entry)
            need(len(data) == entry.file_size, "NATIVE_SIZE")
            files[name] = data
    paths = [p for p in files if p.endswith(".so")]
    need(len(paths) == 1, "NATIVE_EXTENSION")
    path = paths[0]
    match = re.fullmatch(r"([a-zA-Z_]\w*)/([a-zA-Z_]\w*)\." + re.escape(soabi) + r"\.so",
                         path, re.ASCII)
    need(match, "NATIVE_SOABI")
    package, module = match.groups()
    allowed = {path, package + "/__init__.py", package + "/__init__.pyi", package + "/py.typed",
               dist + "/METADATA", dist + "/WHEEL", dist + "/RECORD", dist + "/licenses/LICENSE"}
    need(package + "/__init__.py" in files and all(
        p in allowed or re.fullmatch(re.escape(dist) + r"/sboms/[a-zA-Z0-9_-]+\.cyclonedx\.json", p)
        for p in files), "NATIVE_LAYOUT")
    return files, path, module


def observe(path, module, data):
    # Test/review tooling only. Keep the existing pure path independent.
    from elftools.elf.elffile import ELFFile

    elf = ELFFile(BytesIO(data))
    need(elf.elfclass == 64 and elf.little_endian and elf["e_type"] == "ET_DYN"
         and elf["e_machine"] == "EM_X86_64"
         and 0 < elf["e_phnum"] <= 64 and 0 < elf["e_shnum"] <= 128,
         "NATIVE_ELF")
    segments = list(elf.iter_segments())
    dynamic = [s for s in segments if s["p_type"] == "PT_DYNAMIC"]
    need(len(dynamic) == 1 and all(s["p_type"] != "PT_INTERP"
         and s["p_offset"] + s["p_filesz"] <= len(data)
         and (s["p_flags"] & 3) != 3 for s in segments), "NATIVE_SEGMENT")
    dyn = dynamic[0]
    need(0 < dyn["p_filesz"] <= 4096 and dyn["p_filesz"] % 16 == 0, "NATIVE_DYNAMIC")
    libraries, table = [], {}
    for i in range(dyn["p_filesz"] // 16):
        tag = dyn.get_tag(i)
        kind, value = tag.entry.d_tag, tag.entry.d_val
        if kind == "DT_NULL":
            break
        need(kind not in FORBIDDEN and not (kind == "DT_FLAGS" and value & 4)
             and not (kind == "DT_FLAGS_1" and value & 0x08000000), "NATIVE_POLICY")
        if kind == "DT_NEEDED":
            need(tag.needed in LIBRARIES and tag.needed not in libraries, "NATIVE_LIBRARY")
            libraries.append(tag.needed)
        else:
            need(kind not in table, "NATIVE_DYNAMIC")
            table[kind] = value
    else:
        raise ValueError("NATIVE_TERMINATOR")

    # Use the same dynamic string/symbol/version tables as the program header.
    for section in elf.iter_sections():
        need(not section["sh_flags"] & 0x800 and (section["sh_type"] == "SHT_NOBITS"
             or section["sh_offset"] + section["sh_size"] <= len(data)), "NATIVE_SECTION")
    symbols = elf.get_section_by_name(".dynsym")
    versions = elf.get_section_by_name(".gnu.version_r")
    strings = elf.get_section_by_name(".dynstr")
    need(strings and symbols and versions and strings["sh_addr"] == table["DT_STRTAB"]
         and strings["sh_size"] == table["DT_STRSZ"] <= 65536
         and symbols["sh_addr"] == table["DT_SYMTAB"] and symbols["sh_entsize"] == 24
         and symbols.num_symbols() <= 4096 and versions["sh_addr"] == table["DT_VERNEED"]
         and 0 < versions["sh_info"] == table["DT_VERNEEDNUM"] <= len(libraries)
         and versions["sh_size"] <= 4096, "NATIVE_TABLES")
    init = "PyInit_" + module
    need([s.name for s in symbols.iter_symbols() if s.name.startswith("PyInit_")
          and s["st_shndx"] != "SHN_UNDEF" and s["st_info"]["bind"] == "STB_GLOBAL"
          and s["st_info"]["type"] == "STT_FUNC"] == [init], "NATIVE_INIT")
    required = []
    for version, entries in versions.iter_versions():
        need(version.name in libraries and 0 < version["vn_cnt"] <= 64, "NATIVE_VERSIONS")
        for entry in entries:
            name = entry.name
            need(re.fullmatch(r"(GLIBC|GCC)_[0-9]+(?:\.[0-9]+){1,2}", name)
                 and (name.startswith("GCC_") or Version(name[6:]) <= Version("2.17")),
                 "NATIVE_SYMBOL_FLOOR")
            required.append(version.name + "@" + name)
    need(required, "NATIVE_VERSIONS")
    return {"extension": path, "size_bytes": len(data), "sha256": digest(data),
            "elf": "ELF64-LSB-ET_DYN-EM_X86_64", "init": init, "entry": elf["e_entry"],
            "needed": sorted(libraries), "versions": sorted(required)}
