# MECH 559 Homework 6

[Open the Python notebook](261031398_HW6.ipynb)

## Question 3

The aircraft model (SP1) estimated 33,677.01 lb and 1,999.999442 nm. When all four models were checked together, the same jet weighed 34,006.04 lb and could fly 1,962.58 nm. That falls 37.42 nm short of the required range. The run stopped at its limit of 150 rounds.

![Largest mismatch, aircraft weight, and largest penalty weight over 150 rounds](results/q3/history.png)

## Question 4

| Run | Full-model weight (lb) | Full-model range (nm) | Difference from 2,000 nm | Rounds | Largest mismatch |
|---|---:|---:|---|---:|---:|
| [Default (Q3)](results/q3/) | 34,006.04 | 1,962.58 | 37.42 nm short | 150 | 0.00457 |
| [Stronger penalty](results/q4/beta/) | 32,776.70 | 1,861.25 | 138.75 nm short | 122 | 0.0237 |
| [Looser progress rule](results/q4/gamma/) | 33,853.06 | 1,945.33 | 54.67 nm short | 150 | 0.00502 |
| [Half the inner limits](results/q4/inner/) | 33,661.80 | 1,906.94 | 93.06 nm short | 150 | 0.00984 |
| [SLSQP for propulsion](results/q4/solver/) | 35,456.12 | 2,001.41 | 1.41 nm above | 150 | 3.84e-06 |

Only the SLSQP propulsion run met all 78 physical constraints. It had 1.41 nm of range to spare. It also had the smallest mismatch between the models, but all five runs ended above the target of 0.000001.

Across the first 60 propulsion solves, MADS took 56.714 s and SLSQP took 3.889 s. These times cover only the propulsion step. [Saved timing data](results/q4/sp2_timing.csv)

Each run links to its final values and iteration history. The four changed runs also include their solver settings.
