# Example data and provenance

The four tables are copies of the corresponding CSV inputs of
[R radarsunburst 0.7.1](https://github.com/GourmaryLlis/radarsunburst/tree/82a2be0/data-raw).
`rs.load_dataset("tickets")` and `rs.radar_tickets` each return a fresh pandas DataFrame.

| Table | Rows | Interpretation |
| --- | ---: | --- |
| `radar_tickets` | 1,000 | Fictional support tickets. Each 0/100 flag averages to the percentage meeting the target. |
| `radar_school` | 18 | Fictional tasks, with two class scores. Service has no subgroups. |
| `radar_sunburst_demo` | 40 | Fictional projects for the grouped layout. The [input table](https://github.com/GourmaryLlis/radarsunburst/blob/82a2be0/inst/extdata/demo_data.csv) includes unused covariates. |
| `radar_enrichment` | 28 | Calculated results with abbreviated display labels. Includes one empty branch. |

## Lung tissue example

The R analysis used 60 matched tumour and adjacent tissue pairs from
[GEO GSE19804](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE19804),
[Lu et al. (2010)](https://doi.org/10.1158/1055-9965.EPI-10-0332).
A paired limma model identified 822 genes at BH-adjusted P below 0.05 and
absolute log2 fold change of at least one. Of 7,506 measured genes annotated
in the selected branches, 374 qualified. Enrichment used one-sided
hypergeometric tests with BH adjustment within each level.

The figure uses the five significant subcategories out of 34 and the two
lowest-P pathways per subcategory. Five of these ten pathways had q < 0.05
among 268 tests and carry an asterisk. The outer ring shows hits with absolute
log2 fold change of at least two. Axon guidance keeps an empty row. A gene
can belong to multiple pathways. Counts describe displayed records, not
numbers of unique genes. The repeated subcategory values use `stat="first"`.
`score` is −log10(P), `rich` the share of eligible subcategory genes hit in
percent, and `pathway_RF` the corresponding pathway percentage.

Classification used [KEGG PATHWAY](https://www.kegg.jp/kegg/pathway.html),
human hsa00001. The distribution contains computed statistics and short
display labels. It does not bundle the expression matrix or pathway database.
Consult the [KEGG terms](https://www.kegg.jp/kegg/legal.html) and the original
study before reusing data. The MIT code license does not grant rights to
third-party data. This example illustrates a visualisation, not a clinical test.
