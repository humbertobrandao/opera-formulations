# Reproducing the article

The code is in this repository; the data of the article are attached to a
GitHub release of it. Nothing below needs a commercial solver: the highs image
rebuilds the instances, checks every certificate with the independent verifier
and recomputes the reports. Gurobi is needed only to rerun the comparators.

## 1. Code and data

```
git clone https://github.com/humbertobrandao/opera-formulations.git
cd opera-formulations
git checkout <tag of the article>
python3 tools/repro_fetch.py --tag data-v1
```

`repro_fetch.py` (standard library only) downloads the parts listed in
`MANIFEST.json`, checks the SHA-256 of every part and of every reassembled
archive, and only then extracts them into the repository. Three archives:

| Archive | Content | Extracted to |
|---|---|---|
| `pools.tar` | classifier pools: predictions on the audit and test partitions, labels, split, per dataset and seed | `data/pools/` |
| `results.tar.gz` | per campaign of the article: `campaign.json`, plan, run records; query registries and reports | `results/campaigns/`, `results/avaliacao/`, `results/apoio/`, `results/desenvolvimento/` |
| `certificates.tar` | every NO-GO certificate (zstd) | `results/campaigns/*/certificates/` |

`--only pools results` skips the certificates; `--from DIR` uses parts already
downloaded. Existing files are kept unless `--overwrite` is given. Scheduling
locks are not published, and the integer instances are not stored: they are
rebuilt from the pools, and their SHA-256 must match the registry.

The pools can also be rebuilt from the public datasets (`tools/run.sh
pools-data`, then `pools-cell`); `data/manifest.json` lists the sources (UCI
Machine Learning Repository) and their SHA-256. The datasets remain under the
licenses of their sources.

## 2. Image

```
docker build -f docker/Dockerfile --target highs -t opera-formulations:highs .
```

The build runs the test suite. The campaign names and the method names of the
article are in `NAMES.md` (the records keep the campaign labels).

## 3. Certificates

```
tools/run.sh verify-certificates results/campaigns/avaliacao results/campaigns/verdade-avaliacao \
  results/campaigns/desenvolvimento results/campaigns/ablacoes results/campaigns/certificados-raiz \
  results/campaigns/apoio --out results/verificacao.json
```

For each record with a certificate: the instance is rebuilt from its pool (its
hash must match the registry), the certificate file must have the hash in the
record, and `opfverify` (a separate package that imports nothing from the
solver) must answer `VALIDO`. `--every 10` checks one record in ten. The exit
code is 0 only when every checked certificate is valid.

## 4. Reports

```
tools/run.sh final-report --campaign results/campaigns/avaliacao --out-dir results/avaliacao/relatorio_final \
  --truth-campaigns results/campaigns/verdade-avaliacao results/campaigns/ablacoes results/campaigns/certificados-raiz
tools/run.sh support-report --out-dir results/avaliacao/relatorio_apoio
tools/run.sh test-partition-report --out-dir results/avaliacao/particao_teste
```

`final-report` recomputes the main block, the truth composition and the
confirmatory test; `support-report` the ablations, root certificates, mechanism
sample, support blocks and development block. `test-partition-report` is the
descriptive analysis of the test partition (appendix of the article): it first
checks, on the audit partition, every recorded utility and reference, and only
then evaluates the rules once on the test partition. Its summary
(`resumo_teste.json`) gives, over the three representations, 774 GO cells with
the target exceeded on the test partition in 515 (66.5%) and 1,807 NO-GO cells
with the target exceeded in 35 (1.9%).

## 5. Rerunning the experiments

Every campaign directory holds its plan; `tools/campaign.py launch NAME` runs
the jobs without a record (see `CAMPAIGN.md` and the execution rules in the
README). Times depend on the machine: the article reports them on the machine
recorded in each run (`maquina`, `cpu`, `nucleos`, `imagem`). The comparators
need the gurobi image and a license.
