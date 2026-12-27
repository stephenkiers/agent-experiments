-- Amounts were whole cents for every currency. They are now whole smallest units of the purchase's
-- currency. For a two-decimal currency that is the same number. Purchases stored in a currency with
-- another number of decimals were stored as hundredths and are brought to the new unit here.
UPDATE lines l SET amount = l.amount / 100
  FROM purchases p WHERE p.id = l.purchase_id AND p.currency IN ('JPY', 'KRW');
UPDATE shares s SET amount = s.amount / 100
  FROM lines l JOIN purchases p ON p.id = l.purchase_id WHERE l.id = s.line_id AND p.currency IN ('JPY', 'KRW');
UPDATE returns r SET amount = r.amount / 100
  FROM lines l JOIN purchases p ON p.id = l.purchase_id WHERE l.id = r.line_id AND p.currency IN ('JPY', 'KRW');
UPDATE lines l SET amount = l.amount * 10
  FROM purchases p WHERE p.id = l.purchase_id AND p.currency IN ('KWD', 'BHD');
UPDATE shares s SET amount = s.amount * 10
  FROM lines l JOIN purchases p ON p.id = l.purchase_id WHERE l.id = s.line_id AND p.currency IN ('KWD', 'BHD');
UPDATE returns r SET amount = r.amount * 10
  FROM lines l JOIN purchases p ON p.id = l.purchase_id WHERE l.id = r.line_id AND p.currency IN ('KWD', 'BHD');
