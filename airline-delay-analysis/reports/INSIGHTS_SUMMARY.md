# Executive Insights Summary — Airline Delay & Cancellation Analysis

## 1. Portfolio Headline KPIs

- **Total Scheduled Flights:** 11,996
- **Cancelled Flights:** 378 (**3.15%** cancellation rate)
- **Average Departure Delay:** **19.37 min**
- **Average Arrival Delay:** **17.99 min**
- **On-Time Arrival Rate (OTP-15):** **48.89%**

---

## 2. Three-Airline Benchmark Verification (`AA`, `DL`, `UA`)

| AIRLINE_CODE | AIRLINE_NAME | TOTAL_FLIGHTS | AVG_DEPARTURE_DELAY | AVG_ARRIVAL_DELAY | CANCELLATION_RATE_PCT | OTP_15_PCT |
| --- | --- | --- | --- | --- | --- | --- |
| AA | American Airlines Inc. | 1892 | 18.81 | 17.43 | 3.07 | 47.76 |
| DL | Delta Air Lines Inc. | 2043 | 14.31 | 12.59 | 2.1 | 60.54 |
| UA | United Air Lines Inc. | 1749 | 18.52 | 17.05 | 2.69 | 51.03 |

---

## 3. Performance by Airline

| AIRLINE_CODE | AIRLINE_NAME | TOTAL_FLIGHTS | AVG_DEPARTURE_DELAY | AVG_ARRIVAL_DELAY | CANCELLATION_RATE_PCT | OTP_15_PCT |
| --- | --- | --- | --- | --- | --- | --- |
| F9 | Frontier Airlines Inc. | 982 | 27.06 | 26.5 | 4.38 | 35.09 |
| NK | Spirit Air Lines | 941 | 24.72 | 23.48 | 4.46 | 38.21 |
| B6 | JetBlue Airways | 1095 | 23.53 | 21.95 | 5.02 | 39.83 |
| WN | Southwest Airlines Co. | 2339 | 20.47 | 19.21 | 3.29 | 45.35 |
| AA | American Airlines Inc. | 1892 | 18.81 | 17.43 | 3.07 | 47.76 |
| UA | United Air Lines Inc. | 1749 | 18.52 | 17.05 | 2.69 | 51.03 |
| DL | Delta Air Lines Inc. | 2043 | 14.31 | 12.59 | 2.1 | 60.54 |
| AS | Alaska Airlines Inc. | 955 | 12.76 | 11.22 | 1.36 | 64.96 |

**Key Finding:** **Frontier Airlines Inc. (F9)** exhibits the highest average arrival delay at **26.50 min** (4.38% cancellation rate), whereas **Alaska Airlines Inc. (AS)** leads operational reliability at **11.22 min** average arrival delay (**64.96%** OTP-15).

---

## 4. Top 5 Worst Origin Airports (by Avg Departure Delay)

| ORIGIN_AIRPORT_CODE | CITY | STATE | TOTAL_DEPARTURES | AVG_DEPARTURE_DELAY | AVG_ARRIVAL_DELAY | CANCELLATION_RATE_PCT |
| --- | --- | --- | --- | --- | --- | --- |
| EWR | Newark | NJ | 1171 | 28.6 | 27.46 | 3.25 |
| JFK | New York | NY | 888 | 25.07 | 23.99 | 3.83 |
| ORD | Chicago | IL | 901 | 24.62 | 23.49 | 4.0 |
| DEN | Denver | CO | 941 | 22.11 | 20.85 | 3.29 |
| SFO | San Francisco | CA | 721 | 18.72 | 17.4 | 2.77 |

**Key Finding:** **EWR (Newark, NJ)** is the most congested departure hub with **28.60 min** average departure delay.

---

## 5. Monthly Seasonality

| MONTH_NUM | MONTH_NAME | TOTAL_FLIGHTS | AVG_DEPARTURE_DELAY | AVG_ARRIVAL_DELAY | CANCELLATION_RATE_PCT | OTP_15_PCT |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | January | 976 | 21.12 | 19.95 | 4.2 | 44.75 |
| 2 | February | 996 | 20.35 | 19.31 | 2.81 | 47.36 |
| 3 | March | 1022 | 18.95 | 17.38 | 3.03 | 52.39 |
| 4 | April | 1029 | 14.51 | 12.77 | 2.62 | 58.06 |
| 5 | May | 974 | 17.74 | 16.15 | 2.05 | 52.26 |
| 6 | June | 1005 | 23.33 | 22.32 | 4.08 | 38.89 |
| 7 | July | 1052 | 23.5 | 22.03 | 4.94 | 40.99 |
| 8 | August | 1018 | 21.93 | 20.61 | 1.77 | 42.04 |
| 9 | September | 957 | 14.69 | 13.51 | 3.13 | 57.56 |
| 10 | October | 1019 | 15.1 | 13.61 | 2.45 | 58.34 |
| 11 | November | 935 | 17.41 | 15.94 | 2.57 | 54.64 |
| 12 | December | 1013 | 23.64 | 22.14 | 4.05 | 39.88 |

**Key Finding:** Delay severity peaks in **June** (**22.32 min** avg arrival delay; **4.08%** cancelled), while **April** is the smoothest operating month (**12.77 min** avg arrival delay).

---

## 6. Top 5 Worst Routes (Minimum 20 Flights)

| ROUTE_CODE | TOTAL_FLIGHTS | AVG_DEPARTURE_DELAY | AVG_ARRIVAL_DELAY | CANCELLATION_RATE_PCT |
| --- | --- | --- | --- | --- |
| EWR-ORD | 233 | 44.88 | 44.01 | 3.43 |
| JFK-SFO | 222 | 43.43 | 42.87 | 4.95 |
| EWR-MCO | 271 | 38.24 | 38.2 | 2.95 |
| ORD-BOS | 244 | 37.19 | 36.06 | 7.79 |
| DEN-JFK | 262 | 36.38 | 35.17 | 5.34 |

---

## 7. Delay Cause Attribution & Travel/Food Operations Recommendations

| DELAY_CAUSE | TOTAL_DELAY_MINUTES | SHARE_PCT |
| --- | --- | --- |
| Late Aircraft | 76585.0 | 35.92 |
| Carrier / Airline | 68113.0 | 31.95 |
| Air System (NAS) | 46904.0 | 22.0 |
| Weather | 17025.0 | 7.99 |
| Security | 4566.0 | 2.14 |

### Operational Recommendations (Aviation, Ground Transport & Airport Food/Catering)
1. **Turnaround Buffer & Catering Dispatch Staging:** Because **Late Aircraft** and **Carrier** delays drive the majority of delay minutes, terminal catering and ground-crew dispatchers at congested hubs (`EWR`, `ORD`, `JFK`) should dynamically shift cold-chain meal loading windows using live inbound tail-number tracking rather than static scheduled departure times.
2. **Proactive Meal-Voucher & Concourse Capacity Planning:** Peak disruption months (led by **June**, July, and December) and the Top 5 worst routes should trigger automated passenger meal-voucher inventory scaling and extended concourse food-vendor staffing during evening banks.
3. **Red-Eye Turnaround Auditing:** Overnight schedules crossing midnight require buffer review at high-delay origin hubs to prevent late-night inbound delays from cascading into next-day morning bank cancellations.
