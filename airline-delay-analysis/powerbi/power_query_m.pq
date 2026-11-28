// =============================================================================
// Power Query (M) — Parameterized CSV Ingestion for Star Schema Tables
// Update `pDataFolder` parameter in Power BI Desktop to point to `data/processed`
// =============================================================================

// 1) Parameter: pDataFolder
// "C:\Users\Sambhav Khare\.gemini\antigravity\scratch\airline-delay-analysis\data\processed" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// 2) DIM_AIRLINE
let
    Source = Csv.Document(File.Contents(pDataFolder & "\dim_airline.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"AIRLINE_CODE", type text},
        {"AIRLINE_NAME", type text},
        {"CARRIER_TIER", type text}
    })
in
    Typed

// 3) DIM_AIRPORT (Origin Role-Playing)
let
    Source = Csv.Document(File.Contents(pDataFolder & "\dim_airport.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"AIRPORT_CODE", type text},
        {"AIRPORT_NAME", type text},
        {"CITY", type text},
        {"STATE", type text},
        {"COUNTRY", type text},
        {"LATITUDE", type number},
        {"LONGITUDE", type number}
    })
in
    Typed

// 4) DIM_DATE
let
    Source = Csv.Document(File.Contents(pDataFolder & "\dim_date.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"DATE_KEY", Int64.Type},
        {"FULL_DATE", type date},
        {"YEAR", Int64.Type},
        {"QUARTER", Int64.Type},
        {"MONTH_NUM", Int64.Type},
        {"MONTH_NAME", type text},
        {"DAY_OF_MONTH", Int64.Type},
        {"DAY_OF_WEEK", Int64.Type},
        {"DAY_NAME", type text},
        {"IS_WEEKEND", Int64.Type}
    })
in
    Typed

// 5) DIM_CANCELLATION_REASON
let
    Source = Csv.Document(File.Contents(pDataFolder & "\dim_cancellation_reason.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"REASON_CODE", type text},
        {"REASON_DESC", type text}
    })
in
    Typed

// 6) FACT_FLIGHTS
let
    Source = Csv.Document(File.Contents(pDataFolder & "\fact_flights.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"FLIGHT_ID", Int64.Type},
        {"DATE_KEY", Int64.Type},
        {"AIRLINE_CODE", type text},
        {"ORIGIN_AIRPORT_CODE", type text},
        {"DEST_AIRPORT_CODE", type text},
        {"CANCELLATION_REASON", type text},
        {"ROUTE_CODE", type text},
        {"FLIGHT_NUMBER", Int64.Type},
        {"TAIL_NUMBER", type text},
        {"SCHEDULED_DEP_TS", type datetime},
        {"ACTUAL_DEP_TS", type datetime},
        {"SCHEDULED_ARR_TS", type datetime},
        {"ACTUAL_ARR_TS", type datetime},
        {"DEPARTURE_DELAY", type number},
        {"ARRIVAL_DELAY", type number},
        {"SCHEDULED_TIME", type number},
        {"ELAPSED_TIME", type number},
        {"AIR_TIME", type number},
        {"TAXI_OUT", type number},
        {"TAXI_IN", type number},
        {"DISTANCE_MILES", type number},
        {"CANCELLED", Int64.Type},
        {"DIVERTED", Int64.Type},
        {"IS_OPERATED", Int64.Type},
        {"IS_OVERNIGHT", Int64.Type},
        {"IS_EARLY_DEPARTURE", Int64.Type},
        {"IS_EARLY_ARRIVAL", Int64.Type},
        {"IS_ONTIME_ARRIVAL_15", Int64.Type},
        {"AIR_SYSTEM_DELAY", type number},
        {"SECURITY_DELAY", type number},
        {"AIRLINE_DELAY", type number},
        {"LATE_AIRCRAFT_DELAY", type number},
        {"WEATHER_DELAY", type number},
        {"DELAY_SEVERITY_BUCKET", type text}
    })
in
    Typed
