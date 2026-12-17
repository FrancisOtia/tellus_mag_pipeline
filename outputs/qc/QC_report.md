# Raster quality-control report
*Generated 2026-12-17 05:29*  
Study area: Cornwall and Devon, Southwest England (BGS Tellus South West)

## Overall status

| product   | overall   |   warnings |
|:----------|:----------|-----------:|
| AS        | WARN      |          3 |
| HGPSG     | WARN      |          2 |
| PSG       | WARN      |          2 |
| RTP_1VD   | WARN      |          3 |
| RTP_HGM   | WARN      |          3 |
| TILT      | WARN      |          5 |
| TMI_IGRF  | WARN      |          3 |

## Statistics (full resolution, source rasters)

| product   |   valid_pct |   min |   max |    mean |     std |   spike_pct |
|:----------|------------:|------:|------:|--------:|--------:|------------:|
| TMI_IGRF  |         100 |     0 |   255 | 212.529 | 84.5449 |      0      |
| RTP_1VD   |         100 |     0 |   255 | 213.306 | 83.1384 |      0      |
| AS        |         100 |     0 |   255 | 210.68  | 84.7589 |      0      |
| RTP_HGM   |         100 |     0 |   255 | 211.255 | 84.1811 |      0      |
| PSG       |         100 |    14 |   255 | 224.564 | 62.8432 |      0      |
| HGPSG     |         100 |    14 |   255 | 227.877 | 59.4705 |      0      |
| TILT      |         100 |     0 |   255 | 218.371 | 77.0249 |     24.4481 |

## Checks needing attention

| product   | check            | status   | detail                                                                                                                    |
|:----------|:-----------------|:---------|:--------------------------------------------------------------------------------------------------------------------------|
| TMI_IGRF  | NoData value set | WARN     | No nodata value defined in the file header                                                                                |
| TMI_IGRF  | Single band      | WARN     | 3 bands - only band 1 is used                                                                                             |
| TMI_IGRF  | Exact zeros      | WARN     | 10.92% of valid pixels are exactly 0 (possible fill value)                                                                |
| RTP_1VD   | NoData value set | WARN     | No nodata value defined in the file header                                                                                |
| RTP_1VD   | Single band      | WARN     | 3 bands - only band 1 is used                                                                                             |
| RTP_1VD   | Exact zeros      | WARN     | 10.29% of valid pixels are exactly 0 (possible fill value)                                                                |
| AS        | NoData value set | WARN     | No nodata value defined in the file header                                                                                |
| AS        | Single band      | WARN     | 3 bands - only band 1 is used                                                                                             |
| AS        | Exact zeros      | WARN     | 10.51% of valid pixels are exactly 0 (possible fill value)                                                                |
| RTP_HGM   | NoData value set | WARN     | No nodata value defined in the file header                                                                                |
| RTP_HGM   | Single band      | WARN     | 3 bands - only band 1 is used                                                                                             |
| RTP_HGM   | Exact zeros      | WARN     | 10.33% of valid pixels are exactly 0 (possible fill value)                                                                |
| PSG       | NoData value set | WARN     | No nodata value defined in the file header                                                                                |
| PSG       | Single band      | WARN     | 3 bands - only band 1 is used                                                                                             |
| HGPSG     | NoData value set | WARN     | No nodata value defined in the file header                                                                                |
| HGPSG     | Single band      | WARN     | 3 bands - only band 1 is used                                                                                             |
| TILT      | NoData value set | WARN     | No nodata value defined in the file header                                                                                |
| TILT      | Single band      | WARN     | 3 bands - only band 1 is used                                                                                             |
| TILT      | Tilt value range | WARN     | range 0 to 255 fits neither radians nor degrees                                                                           |
| TILT      | Exact zeros      | WARN     | 8.92% of valid pixels are exactly 0 (possible fill value)                                                                 |
| TILT      | Isolated spikes  | WARN     | 1,021,428 pixels (24.448%) deviate from their 5x5 median by more than 12 robust sigma - inspect for noise / bad line data |

## All checks

| product   | check                 | status   | detail                                                                                                                    |
|:----------|:----------------------|:---------|:--------------------------------------------------------------------------------------------------------------------------|
| TMI_IGRF  | CRS defined           | PASS     | EPSG:27700                                                                                                                |
| TMI_IGRF  | NoData value set      | WARN     | No nodata value defined in the file header                                                                                |
| TMI_IGRF  | Single band           | WARN     | 3 bands - only band 1 is used                                                                                             |
| TMI_IGRF  | Square cells          | PASS     | cell size 34.0191 map units                                                                                               |
| TMI_IGRF  | NaN / inf values      | PASS     | none outside nodata                                                                                                       |
| TMI_IGRF  | NoData coverage       | PASS     | 0.0% nodata (survey edges / outside footprint)                                                                            |
| TMI_IGRF  | Plausible value range | PASS     | min=0, max=255                                                                                                            |
| TMI_IGRF  | Exact zeros           | WARN     | 10.92% of valid pixels are exactly 0 (possible fill value)                                                                |
| TMI_IGRF  | Isolated spikes       | PASS     | 0 pixels (0.0000%) flagged by the local spike test                                                                        |
| TMI_IGRF  | Distribution tails    | INFO     | 0.00% of pixels beyond 10 robust sigma of the global median (heavy tails are normal for magnetic anomalies)               |
| TMI_IGRF  | Overviews present     | INFO     | [2, 4, 8, 16, 32]                                                                                                         |
| RTP_1VD   | CRS defined           | PASS     | EPSG:27700                                                                                                                |
| RTP_1VD   | NoData value set      | WARN     | No nodata value defined in the file header                                                                                |
| RTP_1VD   | Single band           | WARN     | 3 bands - only band 1 is used                                                                                             |
| RTP_1VD   | Square cells          | PASS     | cell size 34.0191 map units                                                                                               |
| RTP_1VD   | NaN / inf values      | PASS     | none outside nodata                                                                                                       |
| RTP_1VD   | NoData coverage       | PASS     | 0.0% nodata (survey edges / outside footprint)                                                                            |
| RTP_1VD   | Plausible value range | PASS     | min=0, max=255                                                                                                            |
| RTP_1VD   | Exact zeros           | WARN     | 10.29% of valid pixels are exactly 0 (possible fill value)                                                                |
| RTP_1VD   | Isolated spikes       | PASS     | 0 pixels (0.0000%) flagged by the local spike test                                                                        |
| RTP_1VD   | Distribution tails    | INFO     | 0.00% of pixels beyond 10 robust sigma of the global median (heavy tails are normal for magnetic anomalies)               |
| RTP_1VD   | Overviews present     | INFO     | [2, 4, 8, 16, 32]                                                                                                         |
| AS        | CRS defined           | PASS     | EPSG:27700                                                                                                                |
| AS        | NoData value set      | WARN     | No nodata value defined in the file header                                                                                |
| AS        | Single band           | WARN     | 3 bands - only band 1 is used                                                                                             |
| AS        | Square cells          | PASS     | cell size 34.0191 map units                                                                                               |
| AS        | NaN / inf values      | PASS     | none outside nodata                                                                                                       |
| AS        | NoData coverage       | PASS     | 0.0% nodata (survey edges / outside footprint)                                                                            |
| AS        | Plausible value range | PASS     | min=0, max=255                                                                                                            |
| AS        | Non-negative product  | PASS     | no negative values                                                                                                        |
| AS        | Exact zeros           | WARN     | 10.51% of valid pixels are exactly 0 (possible fill value)                                                                |
| AS        | Isolated spikes       | PASS     | 0 pixels (0.0000%) flagged by the local spike test                                                                        |
| AS        | Distribution tails    | INFO     | 0.00% of pixels beyond 10 robust sigma of the global median (heavy tails are normal for magnetic anomalies)               |
| AS        | Overviews present     | INFO     | [2, 4, 8, 16, 32]                                                                                                         |
| RTP_HGM   | CRS defined           | PASS     | EPSG:27700                                                                                                                |
| RTP_HGM   | NoData value set      | WARN     | No nodata value defined in the file header                                                                                |
| RTP_HGM   | Single band           | WARN     | 3 bands - only band 1 is used                                                                                             |
| RTP_HGM   | Square cells          | PASS     | cell size 34.0191 map units                                                                                               |
| RTP_HGM   | NaN / inf values      | PASS     | none outside nodata                                                                                                       |
| RTP_HGM   | NoData coverage       | PASS     | 0.0% nodata (survey edges / outside footprint)                                                                            |
| RTP_HGM   | Plausible value range | PASS     | min=0, max=255                                                                                                            |
| RTP_HGM   | Non-negative product  | PASS     | no negative values                                                                                                        |
| RTP_HGM   | Exact zeros           | WARN     | 10.33% of valid pixels are exactly 0 (possible fill value)                                                                |
| RTP_HGM   | Isolated spikes       | PASS     | 0 pixels (0.0000%) flagged by the local spike test                                                                        |
| RTP_HGM   | Distribution tails    | INFO     | 0.00% of pixels beyond 10 robust sigma of the global median (heavy tails are normal for magnetic anomalies)               |
| RTP_HGM   | Overviews present     | INFO     | [2, 4, 8, 16, 32]                                                                                                         |
| PSG       | CRS defined           | PASS     | EPSG:27700                                                                                                                |
| PSG       | NoData value set      | WARN     | No nodata value defined in the file header                                                                                |
| PSG       | Single band           | WARN     | 3 bands - only band 1 is used                                                                                             |
| PSG       | Square cells          | PASS     | cell size 34.0191 map units                                                                                               |
| PSG       | NaN / inf values      | PASS     | none outside nodata                                                                                                       |
| PSG       | NoData coverage       | PASS     | 0.0% nodata (survey edges / outside footprint)                                                                            |
| PSG       | Plausible value range | PASS     | min=14, max=255                                                                                                           |
| PSG       | Exact zeros           | PASS     | 0.000% exact zeros                                                                                                        |
| PSG       | Isolated spikes       | PASS     | 0 pixels (0.0000%) flagged by the local spike test                                                                        |
| PSG       | Distribution tails    | INFO     | 0.00% of pixels beyond 10 robust sigma of the global median (heavy tails are normal for magnetic anomalies)               |
| PSG       | Overviews present     | INFO     | [2, 4, 8, 16, 32]                                                                                                         |
| HGPSG     | CRS defined           | PASS     | EPSG:27700                                                                                                                |
| HGPSG     | NoData value set      | WARN     | No nodata value defined in the file header                                                                                |
| HGPSG     | Single band           | WARN     | 3 bands - only band 1 is used                                                                                             |
| HGPSG     | Square cells          | PASS     | cell size 34.0191 map units                                                                                               |
| HGPSG     | NaN / inf values      | PASS     | none outside nodata                                                                                                       |
| HGPSG     | NoData coverage       | PASS     | 0.0% nodata (survey edges / outside footprint)                                                                            |
| HGPSG     | Plausible value range | PASS     | min=14, max=255                                                                                                           |
| HGPSG     | Non-negative product  | PASS     | no negative values                                                                                                        |
| HGPSG     | Exact zeros           | PASS     | 0.000% exact zeros                                                                                                        |
| HGPSG     | Isolated spikes       | PASS     | 0 pixels (0.0000%) flagged by the local spike test                                                                        |
| HGPSG     | Distribution tails    | INFO     | 0.00% of pixels beyond 10 robust sigma of the global median (heavy tails are normal for magnetic anomalies)               |
| HGPSG     | Overviews present     | INFO     | [2, 4, 8, 16, 32]                                                                                                         |
| TILT      | CRS defined           | PASS     | EPSG:27700                                                                                                                |
| TILT      | NoData value set      | WARN     | No nodata value defined in the file header                                                                                |
| TILT      | Single band           | WARN     | 3 bands - only band 1 is used                                                                                             |
| TILT      | Square cells          | PASS     | cell size 34.0191 map units                                                                                               |
| TILT      | NaN / inf values      | PASS     | none outside nodata                                                                                                       |
| TILT      | NoData coverage       | PASS     | 0.0% nodata (survey edges / outside footprint)                                                                            |
| TILT      | Plausible value range | PASS     | min=0, max=255                                                                                                            |
| TILT      | Tilt value range      | WARN     | range 0 to 255 fits neither radians nor degrees                                                                           |
| TILT      | Exact zeros           | WARN     | 8.92% of valid pixels are exactly 0 (possible fill value)                                                                 |
| TILT      | Isolated spikes       | WARN     | 1,021,428 pixels (24.448%) deviate from their 5x5 median by more than 12 robust sigma - inspect for noise / bad line data |
| TILT      | Distribution tails    | INFO     | 0.00% of pixels beyond 10 robust sigma of the global median (heavy tails are normal for magnetic anomalies)               |
| TILT      | Overviews present     | INFO     | [2, 4, 8, 16, 32]                                                                                                         |
| ALL       | Same CRS              | PASS     | EPSG:27700                                                                                                                |
| ALL       | Same cell size        | PASS     | 34.0191                                                                                                                   |
| ALL       | Same grid shape       | PASS     | 5354x5637                                                                                                                 |
| ALL       | Same extent           | PASS     | left 119245.33..119245.33, top 168898.81..168898.81                                                                       |
| ALL       | Same nodata value     | PASS     | not set                                                                                                                   |