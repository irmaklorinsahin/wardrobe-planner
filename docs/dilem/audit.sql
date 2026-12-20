SELECT version(), now(), app_today(), current_setting('TimeZone');
SELECT count(*) demo_occasions FROM audit.occasions;
SELECT count(*) demo_wears FROM audit.wear_logs;
SELECT count(*) changed_occasions FROM (TABLE audit.occasions EXCEPT TABLE public.occasions) d;
SELECT count(*) changed_wears FROM (TABLE audit.wear_logs EXCEPT TABLE public.wear_logs) d;
SELECT o.user_id > 6 generated, count(*) past, count(w.wear_id) matched
FROM wardrobe_plans p JOIN outfits o USING(outfit_id)
LEFT JOIN wear_logs w ON w.outfit_id=p.outfit_id AND w.worn_date=p.planned_date
WHERE p.planned_date < app_today() GROUP BY 1;
SELECT count(*) FILTER(WHERE w.occasion_id IS DISTINCT FROM o.occasion_id) bad_snapshot,
count(*) FILTER(WHERE worn_date > app_today()) future_seed,
count(*) FILTER(WHERE worn_date > user_today(u.user_id)) future_local,
count(*) FILTER(WHERE worn_date < (u.created_at AT TIME ZONE 'Europe/Istanbul')::date) before_registration,
min(worn_date), max(worn_date)
FROM wear_logs w JOIN outfits o USING(outfit_id) JOIN users u USING(user_id);
WITH expected AS (SELECT wear_id,item_id,worn_date FROM wear_logs JOIN outfit_items USING(outfit_id)),
actual AS (SELECT wear_id,item_id,worn_date FROM item_usage_logs)
SELECT (SELECT count(*) FROM (TABLE expected EXCEPT ALL TABLE actual) m) missing,
(SELECT count(*) FROM (TABLE actual EXCEPT ALL TABLE expected) x) extra,
(SELECT count(*) FROM (SELECT item_id,worn_date FROM expected GROUP BY 1,2 HAVING count(*)>1) c) conflicts,
(SELECT count(*) FROM expected JOIN clothing_items USING(item_id) WHERE worn_date<purchase_date) before_purchase,
(SELECT count(distinct wear_id) FROM actual) covered;
SELECT c.occasion_id,c.user_id,u.role,
(SELECT count(*) FROM outfits o WHERE o.occasion_id=c.occasion_id AND o.user_id=c.user_id) outfits,
(SELECT count(*) FROM wear_logs w JOIN outfits o USING(outfit_id) WHERE w.occasion_id=c.occasion_id AND o.user_id=c.user_id) wears
FROM occasions c LEFT JOIN users u USING(user_id) WHERE NOT c.is_active;
SELECT user_id,count(*) items FROM clothing_items GROUP BY 1 ORDER BY 2 DESC LIMIT 4;
SELECT user_id,count(*) wears FROM wear_logs JOIN outfits USING(outfit_id) GROUP BY 1 ORDER BY 2 DESC LIMIT 4;
