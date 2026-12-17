# Regenerate the independent reference with R radarsunburst 0.7.1 installed.
# Run from the Python repository root. jsonlite is only used by maintainers.
library(radarsunburst)
stopifnot(packageVersion("radarsunburst") == "0.7.1")
presets <- c("classic","standard","paper","night","report")
styles <- lapply(setNames(presets, presets), radarsunburst:::radsun_style)
jsonlite::write_json(styles,"src/radarsunburst/themes.json",auto_unbox=TRUE,pretty=TRUE)
dir.create("tests/fixtures", showWarnings=FALSE)
writeLines(sort(getNamespaceExports("radarsunburst")), "tests/fixtures/exports.txt")
save_case <- function(p, name) {
  n <- radsun_extract(p, "nodes")
  n$path <- NULL
  write.csv(n,paste0("tests/fixtures/",name,"-nodes.csv"),row.names=FALSE)
  pts <- radsun_extract(p,"points")
  pts$tooltip <- NULL
  write.csv(pts,paste0("tests/fixtures/",name,"-points.csv"),row.names=FALSE)
}
for (case in c("tickets","enrichment","school")) {
  source(system.file("examples",paste0(case,".R"),package="radarsunburst"))
  save_case(get(case),case)
}
d <- data.frame(a=c("X","X","X","Y","Z"), b=c("a", NA,"b","a","a"), v=1:5)
save_case(radar_sunburst(d,"v",hierarchy=c("a","b"),style="fan",fandegree=235,rotation=-25) +
            order_root_manual("Y") + radius_root_manual(c(X=110)) +
            order_layer_manual("X","b") + radius_layer_manual("X",c(b=2),unit="radius"),"fan")

save_case(radar_sunburst(radar_sunburst_demo,
  c("score_quality","score_efficiency","score_innovation"),group="series",
  hierarchy=c("main_category","sub_category","leaf_category")), "groups")
save_case(radar_sunburst(radar_school,c("A","B"),hierarchy="subject"),"defaults")
x <- c(1,2,2,3,5,8,13,21,34,55)
stats <- vapply(radarsunburst:::radar_stats, function(f) unname(f(x)), numeric(1))
values <- c(stats, setNames(quantile(x,0:100/100),paste0("p",0:100)))
write.csv(data.frame(stat=names(values),value=values),"tests/fixtures/stats.csv",row.names=FALSE)
