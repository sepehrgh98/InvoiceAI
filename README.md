# InvoiceAI

Extracts key fields from invoice PDFs and images into structured JSON. Two Claude models read each invoice independently; plain Python compares their readings, checks the numbers, and sends anything uncertain to a human with both readings shown.

Work in progress. The design is in [docs/design.md](docs/design.md) and every design decision, with its reason, is in [docs/decisions.md](docs/decisions.md).
