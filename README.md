# Research · Adam J. Suarez

[research.ajsuarez.com](https://research.ajsuarez.com/) is my site for research on subjective beliefs and the foundations of Bayesian statistics.

The interactive example follows two observers as they predict the next coin toss. Move the slider to see how their forecasts change as they see the same evidence.

## Run the homepage locally

~~~sh
pixi install --locked
pixi run --locked build
pixi run --locked check
pixi run --locked serve
~~~

Open [the homepage](http://127.0.0.1:8080/). The build checks the release ZIPs listed in `papers.json`, connects each reader to the catalog and adds links to the corresponding GitHub Actions run. The published site is generated in `build/`.

For an offline build, pass `--assets /path/to/downloads` to the build task with the original release ZIPs in that directory.

## Licenses

The [site software](LICENSE) is available under Apache 2.0. The [photographs and font](site/THIRD_PARTY_NOTICES.md) have separate terms. Each paper and its accompanying software retain the terms specified in that release.
