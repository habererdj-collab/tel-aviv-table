"""Refine broad source categories using the English item name."""
import re

FOOD = [
    ("Fish & chips", r"fish (and|&) chips"),
    ("Schnitzel", r"schnitzel"),
    ("Burgers", r"burgers?|cheeseburgers?|hamburgers?|sliders?"),
    ("Pizza", r"pizzas?|pizzetta"),
    ("Salads", r"salads?|sal\s+ad|fattoush|tabbouleh"),
    ("Hummus", r"hummus|masabacha"),
    ("Falafel", r"falafel"),
    ("Sabich", r"sabich"),
    ("Shawarma", r"shawarma"),
    ("Soup", r"soups?|tom (yam|yum)|gazpacho|tom kha"),
    ("Pasta", r"pasta|spaghetti|linguine|fettucc?ine|rigatoni|penne|gnocchi|ravioli|tortellini|lasagn[ae]|pappardelle|tagliatelle|orecchiette|bucatini|aglio e olio"),
    ("Noodles & ramen", r"noodles?|ramen|udon|soba|pad thai|pad see ew|yakisoba|pad si ew"),
    ("Dumplings & rolls", r"gyoza|dumplings?|dim sum|wontons?|spring rolls?|summer rolls?|siu mai|mandu"),
    ("Sushi", r"sushi|sashimi|nigiri|temaki|maki|spicy tuna roll|salmon roll|avocado roll|yasai roll|koji roll"),
    ("Bagels", r"bagels?"),
    ("Pancakes & waffles", r"pancakes?|waffles?|french toast"),
    ("Toast & tartines", r"avocado toast|open toast|tartines?"),
    ("Tacos & burritos", r"tacos?|burritos?|quesadillas?|enchiladas?|fajitas?|nachos|tostadas?|taquitos?"),
    ("Curry", r"curr(y|ies)|chana masala|tikka masala|dal makhani|butter chicken|korma|vindaloo"),
    ("Rice & risotto", r"risotto|fried rice|biryani|bibimbap|paella|rice bowl"),
    ("Sandwiches", r"sandwich(es)?|panini|banh mi|grilled cheese|in (a )?pita|on challah|club sandwich|cheese toast|toastie|grilled cheese"),
    ("Kebabs & skewers", r"kebabs?|skewers?|yakitori|shishlik|satay|kofta|kofte"),
    ("Steak & beef", r"steaks?|sirloin|rib[ -]?eye|entrecote|beef fillet|beef ribs|brisket|short ribs|osso buco"),
    ("Tartare & ceviche", r"tartares?|carpaccio|ceviche|crudo|tataki"),
    ("Chicken & wings", r"chicken|wings|pargiyot|poussin"),
    ("Fish", r"sea bass|seabass|branzino|salmon|trout|snapper|sea bream|tuna|cod|sardines?|fish fillet|grouper|sole fillet|fish of the day"),
    ("Seafood", r"shrimp|prawns?|calamari|squid|octopus|mussels?|scallops?|crab|lobster|seafood|camarones"),
    ("Duck & goose", r"duck breast|duck confit|duck leg|roast duck|goose breast|foie gras"),
    ("Pork", r"pork|spareribs|pork belly|bacon steak"),
    ("Hot dogs & sausages", r"hot dogs?|sausages?|merguez|chorizo|bratwurst"),
    ("Cheese & charcuterie", r"cheese (?:plate|platter|board)|charcuterie|burrata|stracciatella"),
    ("Plant-based dishes", r"tofu steak|agedashi tofu|tempeh|seitan|tofu scramble|grilled tofu"),
    ("Vegetable dishes", r"artichokes?|cauliflower|aubergines?|eggplants?|kohlrabi|beetroot|broccoli|roasted mushrooms|padron|shishito|edamame|grilled vegetables|roasted vegetables|white beans"),
    ("Fries & potato sides", r"(?:french |potato |sweet potato )?fries|(?:classic |potato )?chips|potato wedges"),
    ("Bread & focaccia", r"focaccia|bruschetta|sourdough|garlic bread|house bread|country bread|pita bread|naan|bread basket|baguette"),
    ("Eggs & breakfast", r"shakshou?ka|pancakes?|omelet(?:te)?|benedict|scrambled eggs|tofu scramble|granola|french toast"),
    ("Cakes & sweets", r"cheesecakes?|brownies?|cookies?|tiramisu|semifreddo|malabi|knafeh|baklava|crème brûlée|parfait brulee|churros|panna cotta|chocolate mousse"),
    ("Ice cream", r"ice creams?|gelato|sorbet|soft serve"),
]
DRINKS = [
    ("Coffee", r"espresso|cappuccino|americano|flat white|macchiato|cortado|cold ?brew|black coffee|iced coffee|turkish coffee"),
    ("Mocktails", r"mocktails?|virgin mojito|virgin margarita|non.alcoholic cocktail|zero.proof cocktail"),
    ("Cocktails", r"cocktails?|negroni|martinis?|mojito|aperol spritz|margarita|daiquiri|old fashioned|mai tai|whisk[ey]+ sour|paloma|moscow mule|bloody mary|mimosa|gimlet|p[ií]na colada|cosmopolitan"),
    ("Beer & cider", r"beers?|ciders?|lager|ipa|stout|heineken|goldstar|tuborg|toburg|weihenstephan|carlsberg|guinness|blue moon|hoegaarden|corona|stella artois"),
    ("Wine", r"wines?|chardonnay|sauvignon|cabernet|riesling|pinot (noir|grigio)|merlot|champagne|prosecco|ros[eé]|shiraz|malbec|cava"),
    ("Tea & matcha", r"matcha|chai|herbal tea|green tea|earl grey|mint tea|black tea|iced tea|(?:fuze|fuse) (?:tea|t)"),
    ("Juice & smoothies", r"juices?|smoothies?|kombucha|lemonade|fresh.squeezed"),
    ("Soft drinks", r"coca.cola|coke|pepsi|sprite|fanta|seven up|7up|soda|san pellegrino|perrier|san benedetto|mineral water|bottled water|seltzer|tonic water"),
    ("Spirits", r"whisk(?:y|ey)|vodka|tequila|mezcal|arak|limoncello|cognac|grappa|ouzo|fernet|sambuca|brandy|(?:shot of )?rum|(?:shot of )?gin"),
]
GENERIC = {"Mains", "Starters", "Extras", "Drinks", "Desserts", "Breakfast", "Sandwiches"}
COMPILED = [(category, re.compile(rf"\b(?:{pattern})\b", re.I)) for category, pattern in FOOD + DRINKS]
DRINK_RULES = COMPILED[len(FOOD):]
RENAMES = {"Soups": "Soup", "Noodles": "Noodles & ramen"}


def refine_category(name, category):
    category = RENAMES.get(category, category)
    if category == "Eggs & breakfast":
        category = "Breakfast"
    if category not in GENERIC:
        return category
    # A dish cooked in wine is still food. The opening name is more useful than its ingredients.
    title = re.split(r"\s+(?:with|served with|topped with|in a sauce of)\s+|[·,;]", name, maxsplit=1, flags=re.I)[0]
    if category in {"Mains", "Starters", "Extras"} and re.search(r"\b(?:sweet potato|cauliflower|celeriac) steak\b", title, re.I):
        return "Vegetable dishes"
    if category == "Breakfast":
        for label, pattern in COMPILED[:len(FOOD)]:
            if label in {"Pancakes & waffles", "Bagels", "Toast & tartines"} and pattern.search(title):
                return label
        return "Eggs & breakfast"
    if category == "Desserts":
        candidates = [rule for rule in COMPILED[:len(FOOD)] if rule[0] in {"Ice cream", "Cakes & sweets"}]
    elif category == "Sandwiches":
        candidates = [rule for rule in COMPILED[:len(FOOD)] if rule[0] in {"Burgers", "Schnitzel", "Sandwiches", "Bagels", "Toast & tartines"}]
    elif category == "Drinks":
        candidates = COMPILED
    else:
        candidates = COMPILED[:len(FOOD)]
    if category in {"Mains", "Starters"}:
        for label, pattern in candidates:
            if label in {"Noodles & ramen", "Pasta", "Tartare & ceviche", "Sushi", "Kebabs & skewers", "Dumplings & rolls"} and pattern.search(title):
                return label
    matches = [(match.start(), order, label) for order, (label, pattern) in enumerate(candidates)
               if (match := pattern.search(title))]
    if matches:
        return min(matches)[2]
    if category == "Mains" and len(title.split()) <= 5:
        for label, pattern in DRINK_RULES:
            if pattern.fullmatch(title.strip()):
                return label
    return category
