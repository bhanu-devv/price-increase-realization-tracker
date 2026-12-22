# Price Increase Realization Tracker

A pricing-operations demo for a specialty ingredients distributor. Compare invoice lines with the price and discount approved for each customer and SKU on the invoice date. Flag pricing exceptions and explain changes in gross margin.

The customers, invoices, prices, and costs are fictional. The demo was inspired by the price increase tracking and margin analysis responsibilities in the Barentz Pricing Analyst posting.

## Walk through one invoice

For `INV-1001 / 1`, the baseline is **$10.00** per unit and the approved net price is **$10.60**. The invoice bills **$10.30** for 100 units.

| Metric | Result |
| --- | ---: |
| Planned increase | $60 |
| Actual increase | $30 |
| Price realization | **50%** |
| Revenue shortfall at actual volume | $30 |
| Margin impact from supplier cost | −$20 |
| Total margin variance vs. plan | **−$50** |

The initial unit cost was $6.00, and the invoice carries a $6.20 unit cost. The margin bridge separates that $20 cost effect from the $30 billing shortfall. A later invoice for the same customer and SKU uses the price schedule effective November 1.

## Run locally

Requires Python 3.10 or later. The report has no external dependencies.

```sh
python analyze.py
python -m unittest -v
```

Open [output/dashboard.html](output/dashboard.html) in a browser. Filter by month and customer, then look at the margin bridge and the invoice exception queue. [output/invoice_audit.csv](output/invoice_audit.csv) contains the line-level calculations and can be opened in Excel or imported into Power BI. Monetary columns ending in `_cents` are integers.

`data/prices.csv` contains effective-dated customer and product prices. `data/invoices.csv` contains the invoice-level inputs. Use `--prices`, `--invoices` and `--output` to run against other files with the same columns.

## Metric definitions

- **Approved net price** equals the approved unit price less the approved unit discount. **Billed net price** uses the same calculation with invoice values. The baseline is the prior net unit price.
- **Price realization** is total realized incremental revenue divided by total planned incremental revenue for lines with a positive planned increase, using actual invoice quantities. It can exceed 100% or be negative.
- **Price shortfall** sums the gap on below-target lines. Overperformance elsewhere does not erase exceptions.
- **Margin variance** is actual gross margin minus planned gross margin at the same actual volume. The bridge sums billed price variance, discount variance, and supplier cost variance.
- A line without a price schedule effective by its invoice date is marked for review. Its comparison against plan is left blank. Duplicate invoice lines and duplicate price schedule keys stop the run.
- The sample models invoiced sales in US dollars. Returns, rebates outside the invoice, and changes in sales volume or mix are outside the modeled margin bridge.
