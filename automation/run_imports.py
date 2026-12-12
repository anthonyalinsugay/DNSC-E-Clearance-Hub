"""Run Registrar sync and signed XML/CSV imports, log each result, archive successes."""
import sys
import shutil
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import create_app
from app.services import sync_registrar, import_library, import_accounting


def archive_source(path: Path, archive_dir: Path) -> None:
    """Move a successfully imported source and its manifest together."""
    archive_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = archive_dir / f"{stamp}_{path.name}"
    shutil.move(str(path), str(destination))
    manifest = Path(str(path) + ".manifest.json")
    if manifest.exists():
        shutil.move(str(manifest), str(destination) + ".manifest.json")


def main():
    app = create_app()
    log_dir = ROOT / "logs"
    archive_dir = ROOT / "archive"
    log_dir.mkdir(parents=True, exist_ok=True)
    lines = [f"DNSC e-Clearance import run: {datetime.now().isoformat(timespec='seconds')}"]
    with app.app_context():
        try:
            count = sync_registrar()
            lines.append(f"Registrar sync: SUCCESS ({count} student records processed)")
        except Exception as exc:
            lines.append(f"Registrar sync: FAILED ({type(exc).__name__}: {exc})")

        for pattern, importer, source_label in (
            ("*.xml", import_library, "Library XML"),
            ("*.csv", import_accounting, "Accounting CSV"),
        ):
            for path in sorted((ROOT / "drop_folder").glob(pattern)):
                try:
                    accepted = importer(path)
                    archive_source(path, archive_dir)
                    lines.append(f"{source_label} {path.name}: SUCCESS ({accepted} accepted); archived")
                except Exception as exc:
                    db_error = f"{type(exc).__name__}: {exc}"
                    lines.append(f"{source_label} {path.name}: FAILED ({db_error}); source retained in drop_folder")

    log = log_dir / f"import_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"Log saved: {log}")


if __name__ == "__main__":
    main()
