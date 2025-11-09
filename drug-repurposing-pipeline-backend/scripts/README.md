# Maintenance Scripts

This directory contains scripts for maintaining and managing the knowledge graph and application.

## Variant Deduplication Script

The `deduplicate_variants.py` script addresses the issue of duplicate gene variants in the Neo4j database. The problem occurs when multiple variant nodes with different IDs but the same names exist in the graph, causing duplicates in query results.

### Usage

Run in analysis mode (only reports, doesn't modify data):

```
python scripts/deduplicate_variants.py
```

Run in cleanup mode (merges duplicate variants):

```
python scripts/deduplicate_variants.py --cleanup
```

Limit the number of variants to process:

```
python scripts/deduplicate_variants.py --limit 10
```

### How it works

1. The script identifies all gene variant nodes with the same name but different IDs
2. For each set of duplicate variants, it analyzes their relationships to gene proteins
3. It determines if the duplicates connect to the same genes or different genes
4. If they connect to the same genes, they can be automatically merged (in cleanup mode)
5. If they connect to different genes, they are flagged for manual review

### Cleanup Process

When merging duplicates, the script:

1. Chooses one variant ID to keep (the first one by default)
2. Transfers all relationships from the duplicate variants to the keeper variant
3. Deletes the duplicate variants
4. Logs all actions for review

### Safety

- By default, the script only runs in analysis mode and does not modify data
- The `--cleanup` flag must be explicitly provided to perform merges
- A detailed log file is created for each run for audit purposes
