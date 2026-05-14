import json
import logging
import os

import pandas as pd


logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


def get_csv_xlsx(data, folder_name, base_name):
    def flatten_json(y):
        out = {}

        def flatten(x, name=""):
            if isinstance(x, dict):
                for a in x:
                    flatten(x[a], f"{name}_{a}" if name else a)
            elif isinstance(x, list):
                for i, a in enumerate(x):
                    flatten(a, f"{name}_{i}" if name else str(i))
            else:
                out[name] = x

        flatten(y)
        return {**out}

    os.makedirs(folder_name, exist_ok=True)

    flatten_data = [flatten_json(item) for item in data if item]
    df = pd.DataFrame(flatten_data)

    csv_path = os.path.join(folder_name, f"{base_name}.csv")
    try:
        df.to_csv(csv_path, index=False, encoding="utf-8")
        logging.info(f"Saved data to {csv_path}")
    except Exception as e:
        logging.error(f"Error saving CSV: {e}", exc_info=True)

    xlsx_path = os.path.join(folder_name, f"{base_name}.xlsx")
    try:
        df.to_excel(xlsx_path, index=False)
        logging.info(f"Saved data to {xlsx_path}")
    except ImportError:
        logging.error("openpyxl not installed; skipping XLSX output.")
    except Exception as e:
        logging.error(f"Error saving XLSX: {e}", exc_info=True)


def _load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))

    datasets = [
        # {
        #     "source": os.path.join(here, "universities", "oman_universities.json"),
        #     "folder": os.path.join(here, "universities_data"),
        #     "base_name": "oman_universities",
        # },
        {
            "source": os.path.join(here, "oman_schools.json"),
            "folder": os.path.join(here, "schools_data"),
            "base_name": "oman_schools",
        }
    ]

    for ds in datasets:
        if not os.path.exists(ds["source"]):
            logging.warning(f"Source file not found: {ds['source']} — skipping.")
            continue
        logging.info(f"Flattening {ds['source']} -> {ds['folder']}")
        data = _load_json(ds["source"])
        get_csv_xlsx(data, ds["folder"], ds["base_name"])
