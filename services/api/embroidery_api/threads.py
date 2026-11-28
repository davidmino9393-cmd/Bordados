"""Hilos a cargar: la lista de bloques del JEF escrito, con el hilo de la carta Janome que la máquina va a pedir.

El JEF no guarda nombres: guarda el número de la carta Janome de cada bloque. Se lee del archivo ya escrito (no de la
paleta pedida), así quien borda ve exactamente qué hilo cargar en cada cambio, y un bloque mínimo (un halo de antialias
que ocupa un cambio de hilo) queda a la vista. Fuera de OpenAPI v0.1, como las inscripciones.
"""
from pydantic import BaseModel

SCHEMA_VERSION = "0.1-threads"
TINY_BLOCK_STITCHES = 30   # un bloque con menos puntadas casi no se ve y igual obliga a cambiar el hilo


class Thread(BaseModel):
    block: int
    janome_number: str | None
    name: str | None
    hex: str
    stitches: int
    tiny: bool


class ThreadSheet(BaseModel):
    schema_version: str = SCHEMA_VERSION
    job_id: str
    chart: str = "Janome (pyembroidery EmbThreadJef)"
    threads: list[Thread]
    tiny_below_stitches: int = TINY_BLOCK_STITCHES


def read_threads(job_id, jef_path):
    import pyembroidery
    pattern = pyembroidery.read(str(jef_path))
    counts, block = [0], 0
    for _x, _y, command in pattern.stitches:
        command &= pyembroidery.COMMAND_MASK
        if command == pyembroidery.COLOR_CHANGE:
            counts.append(0)
            block += 1
        elif command == pyembroidery.STITCH:
            counts[block] += 1
    threads = []
    for index, thread in enumerate(pattern.threadlist):
        stitches = counts[index] if index < len(counts) else 0
        threads.append(Thread(block=index + 1, janome_number=thread.catalog_number, name=thread.description,
                              hex=thread.hex_color(), stitches=stitches, tiny=stitches < TINY_BLOCK_STITCHES))
    return ThreadSheet(job_id=job_id, threads=threads)
