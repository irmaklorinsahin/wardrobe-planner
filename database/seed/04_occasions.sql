/* Occasion IDs after init_db
   1 Casual, 2 Work, 3 Night Out, 4 Formal, 5 Sport, 6 Travel, 7 Date, 8 Home
   9 Campus (user 2), 10 Studio (user 3), 11 Family Visit (user 4)
   12 Presentation (user 5, Dilem), 13 Weekend Trip (user 6)
*/
INSERT INTO occasions (user_id, name, description)
VALUES
    (NULL, 'Casual', 'Everyday relaxed outfits'),
    (NULL, 'Work', 'Office and professional outfits'),
    (NULL, 'Night Out', 'Evening plans with friends'),
    (NULL, 'Formal', 'Formal ceremonies and events'),
    (NULL, 'Sport', 'Exercise and outdoor activities'),
    (NULL, 'Travel', 'Comfortable travel outfits'),
    (NULL, 'Date', 'Outfits for a date'),
    (NULL, 'Home', 'Comfortable outfits at home'),
    (2, 'Campus', 'Lectures and study sessions'),
    (3, 'Studio', 'Creative studio sessions'),
    (4, 'Family Visit', 'Visits to family'),
    (5, 'Presentation', 'University project presentations'),
    (6, 'Weekend Trip', 'Short trips outside the city');
