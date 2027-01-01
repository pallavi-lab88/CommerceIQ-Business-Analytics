/*
CommerceIQ Power Query Parameters (Create each as a Power BI Parameter)
NO PASSWORDS STORED HERE — Power BI Desktop prompts securely for DB credentials.

Create these 5 parameters in Power Query Editor -> Manage Parameters:
  1. pSourceMode   (Text)   : "PostgreSQL" or "CSV" (default: "PostgreSQL")
  2. pDbHost       (Text)   : "localhost"
  3. pDbPort       (Number) : 5432
  4. pDbName       (Text)   : "commerceiq"
  5. pCsvFolder    (Text)   : "C:\Users\npall\OneDrive\Desktop\CommerceIQ-Business-Analytics\data\processed\csv"
*/
"PostgreSQL" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
