
## Table C5. Reservation-boundary checks

The primary rule is > RV; inclusive_ge uses >= RV. Sample strict denotes the evidence-restricted sample. Full confirmation includes the same 5,000 draws and required omissions. Northcraft endpoints are conditional source inferences; lower/upper cases use common source bounds. Beersma x4/x44 preserve the recovered marginals and populated cells. All 123 point cases are saved in outputs/reservation_checks/. The seven alternatives receive full resampling.

| case | sample | n | SC b [bootstrap CI] | R2 difference [bootstrap CI] | current_full_confirmation | original_full_confirmation |
| --- | --- | --- | --- | --- | --- | --- |
| primary_gt | main | 140 | -0.1069 [-0.1518, -0.0485] | 0.2879 [0.0492, 0.4513] | True | True |
| primary_gt | strict | 124 | -0.1256 [-0.1752, -0.0642] | 0.3832 [0.1437, 0.4972] | True | True |
| inclusive_ge | main | 140 | -0.1092 [-0.1571, -0.0480] | 0.2670 [0.0457, 0.4273] | True | True |
| inclusive_ge | strict | 124 | -0.1281 [-0.1793, -0.0654] | 0.3719 [0.1408, 0.4796] | True | True |
| endpoint_x4 | main | 140 | -0.1069 [-0.1518, -0.0485] | 0.2879 [0.0492, 0.4513] | True | True |
| endpoint_x4 | strict | 124 | -0.1256 [-0.1752, -0.0642] | 0.3832 [0.1437, 0.4972] | True | True |
| endpoint_x44 | main | 140 | -0.1069 [-0.1518, -0.0485] | 0.2879 [0.0492, 0.4513] | True | True |
| endpoint_x44 | strict | 124 | -0.1256 [-0.1752, -0.0642] | 0.3832 [0.1437, 0.4972] | True | True |
| lower_x4 | main | 140 | -0.1069 [-0.1518, -0.0485] | 0.2879 [0.0492, 0.4513] | True | True |
| lower_x4 | strict | 124 | -0.1256 [-0.1752, -0.0642] | 0.3832 [0.1437, 0.4972] | True | True |
| lower_x44 | main | 140 | -0.1069 [-0.1518, -0.0485] | 0.2880 [0.0492, 0.4513] | True | True |
| lower_x44 | strict | 124 | -0.1256 [-0.1752, -0.0642] | 0.3832 [0.1437, 0.4972] | True | True |
| upper_x4 | main | 140 | -0.1069 [-0.1518, -0.0485] | 0.2879 [0.0492, 0.4513] | True | True |
| upper_x4 | strict | 124 | -0.1256 [-0.1752, -0.0642] | 0.3832 [0.1437, 0.4972] | True | True |
| upper_x44 | main | 140 | -0.1069 [-0.1518, -0.0485] | 0.2879 [0.0492, 0.4513] | True | True |
| upper_x44 | strict | 124 | -0.1256 [-0.1752, -0.0642] | 0.3832 [0.1437, 0.4972] | True | True |
