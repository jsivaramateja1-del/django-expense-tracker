"""All user-facing text in one place: English and Tenglish (Telangana Telugu in Latin letters).

Plurals are objects with "one" and "other"; the page script picks by the count.
Memes are Tenglish only (shown when the language is Tenglish and the Memes switch is on).
"""

TEXT = {
    "en": {
        # ---- header, drawer, bottom nav ----
        "langBtn": "Tenglish",
        "navHome": "Home", "navMenu": "Menu", "navExpenses": "Expenses", "navIncome": "Income",
        "navReport": "Report", "navAdd": "Add", "addBtn": "Add expense",
        "grpExpenses": "Expenses", "grpMoney": "Money", "grpAccount": "Account",
        "navAddExpense": "Add expense", "navSplit": "Split a bill", "navFriends": "Friends",
        "navAddIncome": "Add income", "navBudgets": "Budgets", "navAddBudget": "Add budget",
        "navExport": "Export CSV", "navPassword": "Password", "navTheme": "Theme",
        "navAdmin": "Admin", "navLogout": "Logout", "navLogin": "Login", "navSignup": "Sign up",
        "memesOn": "Memes: on", "memesOff": "Memes: off",

        # ---- home ----
        "heroTitle": 'Know where your <span class="hl">pocket money</span> goes.',
        "heroSub": "Log a chai, split a lunch, watch the month's budget — all in one tap.",
        "safeLbl": "Safe to spend today",
        "spentWord": "spent", "budgetFoot": "of {amt} budget", "noBudgetNote": "No budget yet — add one",
        "tinyMonth": "this month", "tinyBudget": "{amt} budget", "tinyLimit": "{amt} limit",
        "topLeft": "{name} left", "tinyStreak": "days in a row",
        "tSpent": "Spent", "tLeft": "Left this month", "tStreak": "Logging streak",
        "tIncome": "Income", "tExpenses": "Expenses", "tBalance": "Balance",
        "streakVal": {"one": "1 day", "other": "{n} days"},
        "leftNote": {"one": "{left} left this month ÷ 1 day", "other": "{left} left this month ÷ {n} days"},
        "overNote": "Over by {amt} this month",
        "whereTitle": "Where it went", "pctMonth": "{p}% of the month",
        "catSummary": "Category summary", "totalWord": "Total",
        "catColCategory": "Category", "catColTotal": "Total", "catColCount": "Count",
        "noExpensesYet": "No expenses yet",
        "recentTitle": "Recent expenses",
        "shownOf": "{shown} of {total}",
        "filterAll": "All", "filterFood": "Food", "filterTravel": "Travel", "filterBills": "Bills",
        "filterMonth": "This month",
        "filterCategory": "Category", "filterMonthPick": "Month", "filterMin": "Min ₹", "filterMax": "Max ₹", "filterApply": "Filter", "filterClear": "Clear", "filterSplit": "Split a bill",
        "empty": "No expenses yet. Add your first one!",
        "budgetTitle": "Budget health", "overCat": "Over by {amt}",
        "budgetsEmpty": "No budgets yet — add one",
        "pagePrev": "← Prev", "pageNext": "Next →",
        "pageOf": "Page {p} of {t}",
        "viewExpense": "View expense", "deleteExpense": "Delete expense",
        "deleteExpenseConfirm": "Delete this expense?",
        "deleted": "Deleted", "undo": "Undo", "couldNotDelete": "Could not delete ({code})",
        "splitShareMeta": "split · my share {amt}",

        # ---- detail / forms ----
        "detailDate": "Date", "detailNote": "Note", "back": "← Back",
        "edit": "Edit", "delete": "Delete",
        "splitBill": "Split bill", "fullBill": "Full bill", "myShare": "My share",
        "friendsShares": "Friends' shares",
        "save": "Save", "cancel": "Cancel", "saveBudget": "Save budget",
        "splitTheBill": "Split the bill",
        "addExpenseTitle": "Add expense", "editExpenseTitle": "Edit expense",
        "addIncomeTitle": "Add income", "editIncomeTitle": "Edit income",
        "addFriendTitle": "Add friend", "editFriendTitle": "Edit friend",
        "addBudgetTitle": "Add budget", "editBudgetTitle": "Edit budget",
        "splitTitle": "Split a bill",

        # ---- income ----
        "incomeTitle": "My Income", "incomeEmpty": "No income yet",
        "addIncome": "+ Add income", "byUser": "by {name}", "viewIncome": "View income",
        "deleteIncomeConfirm": "Delete this income?",

        # ---- friends ----
        "friendsTitle": "Friends", "addFriend": "+ Add friend",
        "friendsEmpty": "No friends yet — add one, then split a bill",
        "friendsCount": {"one": "1 friend", "other": "{n} friends"},
        "sharesCount": {"one": "1 share", "other": "{n} shares"},
        "noSharesYet": "no shares yet", "noPhone": "no phone",
        "deleteFriendTitle": "Delete {name}?",
        "friendSharesWarn": "⚠ This friend has {n} share(s) ({amt})",
        "friendSharesNote": "Deleting removes those shares too. The expenses stay, but their split amounts go away.",
        "friendNoShares": "This friend has no shares.",
        "allFriends": "All friends",
        "noFriendsSplit": "No friends yet — a bill needs at least one friend to split.",

        # ---- budgets ----
        "budgetsTitle": "Budgets", "addBudget": "+ Add budget",
        "budgetsCount": {"one": "1 budget", "other": "{n} budgets"},
        "budgetEmptyList": "No budgets yet — add one with “+ Add budget”.",
        "monthlyLimit": "Monthly limit",
        "deleteBudgetTitle": "Delete the {name} budget?",
        "deleteBudgetNote": "Your expenses stay — only the budget limit for this category goes.",

        # ---- delete confirmations ----
        "cannotUndo": "This cannot be undone.", "yesDelete": "Yes, delete",
        "deleteExpenseTitle": "Delete {name} · {amt}?",
        "deleteIncomeTitle": "Delete {name} · {amt}?",

        # ---- report ----
        "reportTitle": "Monthly report", "exportCsv": "Export CSV",
        "noExpensesThisMonth": "No expenses this month",
        "budgetAlerts": "Budget alerts",
        "reportBudgetsEmpty": "No budgets yet — add one from Budgets",
        "biggest": "Biggest expense", "avgDaily": "Avg daily spend",
        "salaryLine": "{p}% of salary spent",
        "overPct": "🚨 Over budget — {p}%", "warnPct": "⚠️ Crossed 80% — {p}%",
        "entriesCount": {"one": "1 entry", "other": "{n} entries"},
        "categoryEntries": "{name} expenses",

        # ---- auth ----
        "loginTitle": "Login", "loginBtn": "Login",
        "newHere": "New here?", "signUpLink": "Sign up",
        "signupTitle": "Sign up", "createAccount": "Create account",
        "alreadyHave": "Already have an account?", "loginLink": "Login",
        "pwChangeTitle": "Change password", "pwChangeBtn": "Change password",
        "pwChangedTitle": "Password changed", "pwChangedText": "Your password is updated.",
        "backToExpenses": "Back to expenses",
        "resetTitle": "Reset password",
        "resetText": "Enter your email address and we'll send you a link to set a new password.",
        "sendResetLink": "Send reset link", "backToLogin": "← Back to login",
        "checkEmailTitle": "Check your email",
        "checkEmailText": "If an account exists with that email, we've sent a link to reset the password.",
        "backToLoginBtn": "Back to login",
        "newPwTitle": "Set a new password",
        "invalidLinkTitle": "Invalid reset link",
        "invalidLinkText": "This password reset link has already been used or has expired. Please request a new one.",
        "requestNewLink": "Request a new link",
        "pwResetDoneTitle": "Password reset",
        "pwResetDoneText": "Your password has been set. You can log in now.",

        # ---- errors ----
        "err404Title": "404 — page not found",
        "err404Text": "This page does not exist. The link may be wrong, or the page moved.",
        "err429Title": "429 — too many attempts",
        "err429Text": "Wait a few minutes, then try again.",
        "err429Retry": "Try again in about {n} seconds.",
        "err403Title": "403 — CSRF check failed",
        "err403Text": "Refresh the page and try again.",
        "err403Reason": "Reason: {reason}",

        # ---- moods (bubble lines) ----
        "moods": {
            "none": ["No budget yet — add one", "Set a budget to see your daily average", "Add a budget to start tracking"],
            "happy": ["Plenty of money left", "Looking good this month", "Nice pace, keep it up"],
            "worried": ["Getting a bit tight", "Watch the small spends", "Halfway there, go easy"],
            "shocked": ["Money is running out!", "Almost at the limit", "Easy now, few days left"],
            "over": ["Budget is crossed", "Over budget this month", "Next month, fresh start"]
        },

        # ---- common Django form errors (translated on the page) ----
        "formErrors": {
            "This field is required.": "This field is required.",
            "The two password fields didn’t match.": "The two password fields didn’t match.",
            "The two password fields didn't match.": "The two password fields didn't match.",
            "This password is too short. It must contain at least 8 characters.": "Password is too short — at least 8 characters.",
            "This password is too common.": "That password is too common.",
            "This password is entirely numeric.": "Password can't be only numbers.",
            "A user with that username already exists.": "That username is taken.",
            "Enter a valid username.": "Enter a valid username.",
            "Enter a valid email address.": "Enter a valid email address.",
            "Passwords do not match.": "Passwords do not match."
        }
    },

    "te": {
        # ---- header, drawer, bottom nav ----
        "langBtn": "English",
        "navHome": "Home", "navMenu": "Menu", "navExpenses": "Karchulu", "navIncome": "Income",
        "navReport": "Report", "navAdd": "Add", "addBtn": "Karchu raayi",
        "grpExpenses": "Karchulu", "grpMoney": "Paisal", "grpAccount": "Account",
        "navAddExpense": "Karchu add", "navSplit": "Bill split", "navFriends": "Friends",
        "navAddIncome": "Income add", "navBudgets": "Budgets", "navAddBudget": "Budget add",
        "navExport": "CSV export", "navPassword": "Password", "navTheme": "Theme",
        "navAdmin": "Admin", "navLogout": "Logout", "navLogin": "Login", "navSignup": "Sign up",
        "memesOn": "Memes: on", "memesOff": "Memes: off",

        # ---- home ----
        "heroTitle": '<span class="hl">Em sangathi mama?</span>',
        "heroSub": "Nee paisal ekkadiki poyinayo chudu",
        "safeLbl": "Ivala karchu cheyyochu",
        "spentWord": "karchu ayyindi", "budgetFoot": "{amt} budget lo", "noBudgetNote": "Inka budget ledu — okati add cheyyi",
        "tinyMonth": "ee nela", "tinyBudget": "{amt} budget", "tinyLimit": "{amt} limit",
        "topLeft": "{name} migilindi", "tinyStreak": "roju rojuki",
        "tSpent": "Karchu", "tLeft": "Nela lo migilindi", "tStreak": "Streak",
        "tIncome": "Income", "tExpenses": "Karchulu", "tBalance": "Balance",
        "streakVal": {"one": "1 roju", "other": "{n} rojulu"},
        "leftNote": {"one": "Ee nela inka {left} undi ÷ 1 roju", "other": "Ee nela inka {left} undi ÷ {n} rojulu"},
        "overNote": "Budget daatindi — {amt} ekkuva",
        "whereTitle": "Paisal ekkadiki poyayi?", "pctMonth": "{p}% ee nela di",
        "catSummary": "Category summary", "totalWord": "Total",
        "catColCategory": "Category", "catColTotal": "Total", "catColCount": "Count",
        "noExpensesYet": "Inka em karchu kaale",
        "recentTitle": "Recent karchulu",
        "shownOf": "{total} lo {shown}",
        "filterAll": "All", "filterFood": "Food", "filterTravel": "Travel", "filterBills": "Bills",
        "filterMonth": "Ee nela",
        "filterCategory": "Category", "filterMonthPick": "Nela", "filterMin": "Min ₹", "filterMax": "Max ₹", "filterApply": "Filter", "filterClear": "Clear", "filterSplit": "Bill split",
        "empty": "Inka em karchu kaale. Nammala?",
        "budgetTitle": "Budget lekka", "overCat": "Daatindi — {amt} ekkuva",
        "budgetsEmpty": "Inka budget ledu — eeda add cheyyi",
        "pagePrev": "← Prev", "pageNext": "Next →",
        "pageOf": "Page {p} / {t}",
        "viewExpense": "Karchu chudu", "deleteExpense": "Karchu teesey",
        "deleteExpenseConfirm": "Ee karchu teeseyala?",
        "deleted": "Teesesam", "undo": "Wapas", "couldNotDelete": "Teeseyaledu ({code})",
        "splitShareMeta": "split · na share {amt}",

        # ---- detail / forms ----
        "detailDate": "Date", "detailNote": "Note", "back": "← Back",
        "edit": "Edit", "delete": "Delete",
        "splitBill": "Bill split", "fullBill": "Full bill", "myShare": "Na share",
        "friendsShares": "Friends shares",
        "save": "Save", "cancel": "Cancel", "saveBudget": "Budget save",
        "splitTheBill": "Bill split chey",
        "addExpenseTitle": "Karchu add", "editExpenseTitle": "Karchu edit",
        "addIncomeTitle": "Income add", "editIncomeTitle": "Income edit",
        "addFriendTitle": "Friend add", "editFriendTitle": "Friend edit",
        "addBudgetTitle": "Budget add", "editBudgetTitle": "Budget edit",
        "splitTitle": "Bill split",

        # ---- income ----
        "incomeTitle": "Naa income", "incomeEmpty": "Inka income levu",
        "addIncome": "+ Income add", "byUser": "{name} chesadu", "viewIncome": "Income chudu",
        "deleteIncomeConfirm": "Ee income teeseyala?",

        # ---- friends ----
        "friendsTitle": "Friends", "addFriend": "+ Friend add",
        "friendsEmpty": "Inka friends ledu — jaldi ga okati add cheyyi, tarvata bill split cheyyochu",
        "friendsCount": {"one": "1 friend", "other": "{n} friends"},
        "sharesCount": {"one": "1 share", "other": "{n} shares"},
        "noSharesYet": "inka shares levu", "noPhone": "phone ledu",
        "deleteFriendTitle": "{name} ni teeseyala?",
        "friendSharesWarn": "⚠ Ee friend ki {n} share(s) ({amt}) unnayi",
        "friendSharesNote": "Teeseste aa shares kuda potayi. Karchulu untayi, kaani split amount poyindi.",
        "friendNoShares": "Ee friend ki shares emi levu.",
        "allFriends": "Anni friends",
        "noFriendsSplit": "Inka friends ledu — bill split cheyyadaniki okati aina friend kavali.",

        # ---- budgets ----
        "budgetsTitle": "Budgets", "addBudget": "+ Budget add",
        "budgetsCount": {"one": "1 budget", "other": "{n} budgets"},
        "budgetEmptyList": "Inka budget ledu — “+ Budget add” tho add cheyyi.",
        "monthlyLimit": "Nela limit",
        "deleteBudgetTitle": "{name} budget teeseyala?",
        "deleteBudgetNote": "Karchulu untayi — ee category budget limit matrame poyindi.",

        # ---- delete confirmations ----
        "cannotUndo": "Idi wapas raadu.", "yesDelete": "Avunu, teesey",
        "deleteExpenseTitle": "{name} · {amt} teeseyala?",
        "deleteIncomeTitle": "{name} · {amt} teeseyala?",

        # ---- report ----
        "reportTitle": "Nela report", "exportCsv": "CSV export",
        "noExpensesThisMonth": "Ee nela em karchu ledu",
        "budgetAlerts": "Budget alerts",
        "reportBudgetsEmpty": "Inka budget ledu — aada add cheyyi",
        "biggest": "Pedda karchu", "avgDaily": "Rojuki average",
        "salaryLine": "Salary lo {p}% karchu ayyindi",
        "overPct": "🚨 Budget daatindi — {p}%", "warnPct": "⚠️ 80% daatindi — {p}%",
        "entriesCount": {"one": "1 entry", "other": "{n} entries"},
        "categoryEntries": "{name} karchulu",

        # ---- auth ----
        "loginTitle": "Login", "loginBtn": "Login",
        "newHere": "Kotha vaadiva?", "signUpLink": "Sign up",
        "signupTitle": "Sign up", "createAccount": "Account cheyyi",
        "alreadyHave": "Account unda?", "loginLink": "Login",
        "pwChangeTitle": "Password maarchu", "pwChangeBtn": "Password maarchu",
        "pwChangedTitle": "Password maarcham", "pwChangedText": "Nee password update ayyindi.",
        "backToExpenses": "Karchulaki vellu",
        "resetTitle": "Password reset",
        "resetText": "Email pettu — kotha password set cheyyadaniki link pampistam.",
        "sendResetLink": "Link pampu", "backToLogin": "← Login ki vellu",
        "checkEmailTitle": "Email chudu",
        "checkEmailText": "Aa email tho account unte, reset link pampinam.",
        "backToLoginBtn": "Login ki vellu",
        "newPwTitle": "Kotha password pettu",
        "invalidLinkTitle": "Link pani cheyyadu",
        "invalidLinkText": "Ee reset link vadilesi undi leda time ayyindi. Kotha link adugu.",
        "requestNewLink": "Kotha link adugu",
        "pwResetDoneTitle": "Password reset ayyindi",
        "pwResetDoneText": "Password set ayyindi. Ippudu login avvachu.",

        # ---- errors ----
        "err404Title": "404 — ee page eda poyindo",
        "err404Text": "Ee page ledu. Link tappu undochu, leda page move ayindi.",
        "err429Title": "429 — aagu ra, konchem saans teesko",
        "err429Text": "Konni nimisham aagandi, tarvata malli try cheyandi.",
        "err429Retry": "Inka {n} seconds lo try chey.",
        "err403Title": "403 — CSRF check fail ayyindi",
        "err403Text": "Page refresh chesi malli try chey.",
        "err403Reason": "Reason: {reason}",

        # ---- moods (bubble lines) ----
        "moods": {
            "none": ["Inka budget ledu — okati add cheyandi", "Budget pettandi, appudu lekka chudandi", "Budget add cheste daily average kanipistundi"],
            "happy": ["Mastu paisal unnai", "Inka chala undi", "Super mama, continue chey"],
            "worried": ["Konchem choosko mama", "Jara pailam mama", "Chinna karchulu thakkuva chey"],
            "shocked": ["Paisal ayipothunnai!", "Inka konni rojulu pettuko", "Jara aapuko mama"],
            "over": ["Budget daatindi", "Ee nela budget daatindi", "Parvaledu, next month fresh start"]
        },

        # ---- common Django form errors ----
        "formErrors": {
            "This field is required.": "Idi kaali ga undi — fill cheyyi.",
            "The two password fields didn’t match.": "Rendu passwords match avvaledu.",
            "The two password fields didn't match.": "Rendu passwords match avvaledu.",
            "This password is too short. It must contain at least 8 characters.": "Password chinnadi — kamse kam 8 characters kavali.",
            "This password is too common.": "Ee password chala common.",
            "This password is entirely numeric.": "Password lo numbers matrame unte kudadu.",
            "A user with that username already exists.": "Ee username already undi.",
            "Enter a valid username.": "Sariyaina username pettu.",
            "Enter a valid email address.": "Sariyaina email pettu.",
            "Passwords do not match.": "Passwords match avvaledu."
        }
    }
}

# Meme reactions — Tenglish only, shown when the language is Tenglish and Memes are on.
# Every moment has up to 4 lines; one is picked at random.
MEMES = {
    "added": ["Raasukunna mama!", "Note chesam mama!", "Karchu add ayyindi!", "Lekka lo pettam!"],
    "fine": ["Mastu paisal unnai", "Inka chala undi mama", "Safe ga unnav, continue!"],
    "low": ["Pailam mama!", "Climax daggarlo unnam", "Jara aapuko mama", "Inka konni rojulu pettuko"],
    "over": ["Interval lone paisal khatam!", "Budget daatindi mama!", "Next month fresh start!"],
    "monthEnd": ["Blockbuster nela mama!", "Nela end ki safe ga unnav!", "Last days, full happy!"],
    "streak": ["Hero entry! {n} rojulu", "Hero entry! {n} rojulu — continue chey"],
    "split": ["Multi-starrer bill!", "Friends tho bill split — super!"],
    "undo": ["Retake! Wapas vachindi", "Retake mama! Undo ayyindi"],
    "empty": ["Inka em karchu kaale. Nammala?", "Page khaali mama — okati add chey"],
    "notFound": ["Ee page eda poyindo", "Ee page eda poyindo mama"],
    "tooMany": ["Aagu ra, konchem saans teesko", "Aagu ra mama, konchem saans teesko"],
}
