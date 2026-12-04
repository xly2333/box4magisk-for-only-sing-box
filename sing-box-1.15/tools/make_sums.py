"""Write SHA256SUMS.txt for the delivery directory."""
import hashlib
import pathlib

d = pathlib.Path(__file__).resolve().parent.parent / "box4-sb115"
rows = []
for p in sorted(d.iterdir()):
    if p.is_file() and p.name != "SHA256SUMS.txt":
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        rows.append(f"{digest}  {p.name}  {p.stat().st_size}")
(d / "SHA256SUMS.txt").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
print("\n".join(rows))
