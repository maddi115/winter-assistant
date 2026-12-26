"""F2 - filter 2, your words. She learns how you write from your own chat messages, and compares it with how AIs write. All on this PC, by counting. No AI.

It only looks at HOW something is written: capitals, full stops, apostrophes, long words, slang, dots.... Never at what it's about, or everything
about business would look like an AI wrote it.
"""
import math
import re

SLANG = re.compile(r"\b(?:u|ur|lol|lmao|bro|idk|tbh|ngl|gonna|wanna|gotta|kinda|pls|plz|dude|yo|yeah|nah|umm?|uh|hmm+|ok|okay|omg|wtf|shit|fuck\w*|damn|cuz|tho|btw|af|dope|sucks?|crazy|stuff|super)\b", re.I)
BARE = re.compile(r"\b(?:im|ive|id|dont|cant|wont|didnt|doesnt|isnt|wasnt|thats|whats|youre|theyre|lets|couldnt|shouldnt|wouldnt|havent)\b", re.I)
MARKS = {
    "starts with a capital": lambda t, w: t[:1].isupper(),
    "ends with a full stop": lambda t, w: bool(re.search(r"[^.][.:;]$", t)),
    "i, not I": lambda t, w: bool(re.search(r"(?:^|\s)i(?:\s|'|$)", t)),
    "dont, im, cant": lambda t, w: bool(BARE.search(t)),
    "don't, it's": lambda t, w: bool(re.search(r"\w['’](?:t|s|re|ll|ve|m|d)\b", t)),
    "slang": lambda t, w: bool(SLANG.search(t)),
    "dashes, arrows, bold": lambda t, w: bool(re.search(r"[—–→•“”]|\*\*|\w: \w", t)),
    "emoji in front": lambda t, w: bool(re.match(r"\W*[\U0001F300-\U0001FAFF\u2600-\u27BF]", t)),
    "long words": lambda t, w: sum(len(x) for x in w) / max(1, len(w)) >= 5.4,
    "2 very long words": lambda t, w: sum(len(x) >= 10 for x in w) >= 2,
    "a-b words": lambda t, w: bool(re.search(r"[a-z]{3,}-[a-z]{3,}", t)),
    "??? ... :::": lambda t, w: bool(re.search(r"[?!:.]{2,}|\s[?!]", t)),
    "i, me, my": lambda t, w: any(x.lower() in ("i", "me", "my", "im", "ive") for x in w),
    "only capitals in front": lambda t, w: len(w) >= 4 and sum(x[:1].isupper() for x in w) >= 0.6 * len(w),
    "commas": lambda t, w: t.count(",") >= 2,
}
# how AIs write, made up. What she finds in your notes comes on top of it
EXAMPLES = """Here's a comprehensive plan to help you get started.
This approach leverages existing infrastructure while minimizing upfront costs.
Refined the strategy toward sustainable, repeatable growth.
Focus on high-value customers who already understand the problem.
These trends point to strong demand—exactly where small teams can compete.
**Key takeaway:** Start with one channel and expand once it is profitable.
Step 1: Validate the concept with a small group of potential users.
Build a landing page that clearly communicates your value proposition.
Get your first five customers from local communities
Average revenue: $2,000 per month with minimal overhead.
Would you like me to create a detailed timeline for the next phase?
The primary challenge is differentiation in an increasingly crowded market.
Automated workflows reduce manual effort and improve overall consistency.
Consider partnering with established organizations to accelerate adoption.
Low competition, high demand, and recurring revenue make this an attractive option.
Risk: Platform dependency could limit long-term scalability.
Prioritized opportunities based on feasibility, demand, and profitability.
Your target audience includes freelancers, small agencies, and consultants.
Launch a pilot program → gather feedback → iterate quickly
It's important to note that results may vary depending on implementation.
Identify underserved segments where customers actively seek solutions.
In summary, the opportunity is significant but requires careful execution.
Offer a limited-time discount to encourage early commitments.
Track conversion rates, retention, and customer acquisition cost weekly.""".split("\n")
LEAST, STRONG, ENOUGH = 200, 1.6, 0.5                        # messages she needs, how much one mark can weigh, and the points a line needs in a note with an AI in it


def marks(text):
    words = re.findall(r"[A-Za-z][A-Za-z'’]*", text)
    return [f(text, words) for f in MARKS.values()]


class Voice:
    """yours = your messages, theirs = lines an AI wrote. ready = False when there are too few messages to learn from."""
    def __init__(self, yours, theirs=()):
        yours, theirs = [t for t in yours if len(t.split()) >= 4], [t for t in theirs if len(t.split()) >= 4][:4000]
        self.ready = len(yours) >= LEAST
        self.worth = []
        a = [marks(t) for t in yours]
        b = [marks(t) for t in EXAMPLES] * max(1, len(theirs) // (2 * len(EXAMPLES))) + [marks(t) for t in theirs]
        for k in range(len(MARKS)):
            p, q = (sum(m[k] for m in a) + 1) / (len(a) + 2), (sum(m[k] for m in b) + 1) / (len(b) + 2)
            cap = lambda x: max(-STRONG, min(STRONG, x))
            self.worth.append((cap(math.log(p / q)), cap(math.log((1 - p) / (1 - q)))))

    def points(self, text):
        """Above 0 = it sounds like you. Below 0 = it sounds like an AI."""
        return sum(yes if m else no for m, (yes, no) in zip(marks(text), self.worth))

    def sounds_like_you(self, text):
        return not self.ready or self.points(text) > ENOUGH
