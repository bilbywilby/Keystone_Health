import re
import argparse
from pathlib import Path
from collections import defaultdict

# Regex for [CIT-XXXX]
CITATION_PATTERN = r"\[(CIT-\d+)\]"
LEDGER_FILENAME = "CITATIONS.md"

def get_ledger_ids(target_dir):
    ledger_path = Path(target_dir) / LEDGER_FILENAME
    if not ledger_path.exists():
        return set()
    # Extract all CIT-XXXX patterns from the ledger
    return set(re.findall(r"CIT-\d+", ledger_path.read_text(encoding="utf-8")))

def audit_directory(target_dir):
    target_path = Path(target_dir)
    ledger_ids = get_ledger_ids(target_path)
    
    if ledger_ids is None:
        print(f"❌ Error: {LEDGER_FILENAME} not found in {target_dir}")
        return

    # Map: CitationID -> List of files where it appears
    usage_map = defaultdict(list)
    files_scanned = 0

    for md_file in target_path.rglob("*.md"):
        if md_file.name == LEDGER_FILENAME:
            continue
        
        files_scanned += 1
        content = md_file.read_text(encoding="utf-8")
        matches = set(re.findall(CITATION_PATTERN, content))
        for match in matches:
            # Store relative path for cleaner reporting
            usage_map[match].append(str(md_file.relative_to(target_path)))

    used_ids = set(usage_map.keys())
    orphans = used_ids - ledger_ids
    deadwood = ledger_ids - used_ids

    print(f"\n🦆 Citation Audit Report: {target_dir}")
    print(f"{'='*40}")
    print(f"Files scanned:     {files_scanned}")
    print(f"Ledger entries:    {len(ledger_ids)}")
    print(f"Unique citations:  {len(used_ids)}")
    print(f"{'='*40}")

    if orphans:
        print(f"\n❌ ORPHANS (Used in text, missing from ledger):")
        for cid in sorted(orphans):
            files = ", ".join(usage_map[cid])
            print(f"  - {cid}  -->  found in: {files}")
    else:
        print("\n✅ No orphaned citations found.")

    if deadwood:
        print(f"\n⚠️  DEADWOOD (In ledger, unused in text):")
        for cid in sorted(deadwood):
            print(f"  - {cid}")
    else:
        print("\n✅ No unused ledger entries found.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Audit Markdown citations against a CITATIONS.md ledger.")
    parser.add_argument("target", help="Path to the repository to audit")
    args = parser.parse_args()
    
    audit_directory(args.target)

