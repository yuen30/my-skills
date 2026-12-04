Read when a table or calculation touches Thai tax, addresses, branches, tax IDs or fiscal periods (invoices, receipts, purchase, payment, customer/supplier masters).

# Thai business rules (user rules)

1. **VAT:** rate comes from a master/config table (currently 7%), never hard-coded. Before designing, ask whether VAT is rounded per line or per document. Round HALF_UP to 2 decimals using the decimal type. Store `amount_before_vat`, `vat_amount`, `amount_total` as separate columns; snapshot the rate on the document.
2. **Withholding tax (ภาษีหัก ณ ที่จ่าย):** rates per income type (1%, 2%, 3%, 5%, ...) live in a master table; the payment stores the type, rate snapshot, base and amount. Plan for the 50 ทวิ certificate and the ภ.ง.ด.3/53 reports.
3. **Tax ID:** 13 digits, validate the checksum at the boundary: `check = (11 - sum(d[i] * (13 - i) for i in 0..11) % 11) % 10`, must equal `d[12]`. Unique per company in the customer/supplier master.
4. **Branch code:** 5 digits, `00000` = สำนักงานใหญ่, else สาขาที่ `NNNNN`. Stored with the tax ID on company, customer and supplier masters and snapshotted on tax documents.
5. **Address master:** จังหวัด / อำเภอ-เขต / ตำบล-แขวง / รหัสไปรษณีย์ as master tables with FKs, seeded from an official dataset. Documents snapshot the full address text at issue time.
6. **Fiscal year and periods:** fiscal year start month is per company (not always January). A `fiscal_periods` table with `is_closed`; posting into a closed period is rejected in the application layer.
