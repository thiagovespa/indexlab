"""Writes the files that come from code: `schemas/` and the data of `small_65536`.

Run it after a change to a file format or to the small dataset, and copy the
checksums it prints into `catalog/catalog.toml`.
"""

import json
import subprocess

from indexlab import resources
from indexlab.build import build_generator, find_compiler
from indexlab.datasets import dataset_folder, file_sha256, generate_query_set, load_catalog
from indexlab.models import PUBLISHED

SMALL_DATASET_SEED = 20261224


def schema_text(name: str) -> str:
    schema = PUBLISHED[name].model_json_schema()
    schema = {"$schema": "https://json-schema.org/draft/2020-12/schema"} | schema
    return json.dumps(schema, indent=2) + "\n"


def main() -> None:
    for name in PUBLISHED:
        (resources.root() / "schemas" / f"{name}.schema.json").write_text(schema_text(name))

    generator = build_generator(find_compiler(None))
    catalog = load_catalog()
    [small] = [entry for entry in catalog.dataset if entry.name == "small_65536"]
    folder = dataset_folder(small)
    keys = folder / "keys.bin"
    subprocess.run([generator, "small-dataset", str(SMALL_DATASET_SEED), keys], check=True)
    print(f"small_65536 {file_sha256(keys)}")
    for entry in catalog.query_set:
        if entry.dataset == small.name:
            out = folder / f"{entry.name}.bin"
            generate_query_set(generator, entry, keys, out)
            print(f"{entry.name} {file_sha256(out)}")


if __name__ == "__main__":
    main()
