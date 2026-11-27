import argparse
import re
import sys
from pathlib import Path
from collections import defaultdict

CITATION_REGEX = re.compile(r'\[(CIT-\d+)\]')
LEDGER_FILE = "CITATIONS.md"

def get_ledger_ids(target_dir):
    ledger_path = Path(target_dir) / LEDGER_FILE
    if not ledger_path.exists():
        return None
    content = ledger_path.read_text(encoding="utf-8")
    return set(CITATION_REGEX.findall(content))

def scan_repo_citations(target_dir):
    citations_map = defaultdict(set)
    all_found = set()
    
    for md_file in Path(target_dir).rglob("*.md"):
        if md_file.name == LEDGER_FILE:
            continue
        content = md_file.read_text(encoding="utf-8", errors="ignore")
        found = CITATION_REGEX.findall(content)
        for cit in found:
            citations_map[cit].add(md_file.relative_to(target_dir))
            all_found.add(cit)
            
    return all_found, citations_map

def run_audit(args):
    target = Path(args.path)
    ledger_ids = get_ledger_ids(target)
    
    if ledger_ids is None:
        print(f"Error: Ledger file '{LEDGER_FILE}' not found in {target}")
        sys.exit(1)
        
    all_found, citations_map = scan_repo_citations(target)
    
    orphans = all_found - ledger_ids
    deadwood = ledger_ids - all_found
    
    if not orphans and not deadwood:
        print("✅ All citations are synchronized. Quack!")
        sys.exit(0)
        
    if orphans:
        print("\n🚨 Orphaned Citations (Used in text, missing from ledger):")
        for cit in sorted(orphans):
            files = ", ".join(sorted(str(f) for f in citations_map[cit]))
            print(f"  - {cit} (found in: {files})")
            
    if deadwood:
        print("\n💀 Deadwood Citations (In ledger, unused in text):")
        for cit in sorted(deadwood):
            print(f"  - {cit}")
            
    sys.exit(1) # Fail for CI/CD Gatekeeper

def run_discover(args):
    all_found, _ = scan_repo_citations(Path(args.path))
    if not all_found:
        print("No citations found. Quack!")
    else:
        print("\n".join(sorted(all_found)))

def run_seed(args):
    target = Path(args.path)
    all_found, _ = scan_repo_citations(target)
    ledger_ids = get_ledger_ids(target) or set()
    
    new_ids = sorted(all_found - ledger_ids)
    if not new_ids:
        print("No new citations to seed. Quack!")
        return

    ledger_path = target / LEDGER_FILE
    with open(ledger_path, "a", encoding="utf-8") as f:
        if ledger_path.stat().st_size > 0 and not ledger_path.read_text().endswith("\n"):
            f.write("\n")
        for cit in new_ids:
            f.write(f"{cit} Description\n")
            
    print(f"Successfully seeded {len(new_ids)} citations into {LEDGER_FILE}. Quack!")

def main():
    parser = argparse.ArgumentParser(description="Keystone Citation Toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Audit command
    audit_p = subparsers.add_parser("audit", help="Audit citations against ledger")
    audit_p.add_argument("path", help="Target repository directory")
    audit_p.set_defaults(func=run_audit)

    # Discover command
    disc_p = subparsers.add_parser("discover", help="List all citations in repo")
    disc_p.add_argument("path", help="Target repository directory")
    disc_p.set_defaults(func=run_discover)

    # Seed command
    seed_p = subparsers.add_parser("seed", help="Seed missing citations into ledger")
    seed_p.add_argument("path", help="Target repository directory")
    seed_p.set_defaults(func=run_seed)

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
