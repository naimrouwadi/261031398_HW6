"""Export the solver's numerical history for the homework."""
import csv
from pathlib import Path


def save_history(source, destination):
    """Keep the iteration number and numerical results in the published history."""
    destination = Path(destination)
    staged = destination.with_suffix(".tmp")
    with Path(source).open(encoding="utf-8", newline="") as reader_file, staged.open(
        "w", encoding="utf-8", newline=""
    ) as writer_file:
        reader = csv.reader(reader_file, skipinitialspace=True)
        writer = csv.writer(writer_file, lineterminator="\n")
        headers = next(reader)
        keep = [i for i, name in enumerate(headers) if name.strip() != "Time"]
        writer.writerow([headers[i].strip() for i in keep])
        for row in reader:
            if row:
                if len(row) != len(headers):
                    raise ValueError("The solver history contains an incomplete row.")
                writer.writerow([row[i].strip() for i in keep])
    staged.replace(destination)
