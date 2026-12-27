"""What each type of connection means. General reasoning, shown apart from what a document says."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Kind:
    id: str
    label: str
    out: str  # what the receiving company is to the one the line starts from
    into: str  # what the starting company is to the one that receives
    direct: bool
    two_way: bool
    why: str
    effect: str
    weaken: str
    strengthen: str
    monitor: str


KINDS = {k.id: k for k in (
    Kind("supplies", "Supply", "Customer", "Supplier", True, False,
         "The buyer needs something it does not make itself.",
         "If the buyer sells more, the supplier usually does too. If the supplier has problems, "
         "the buyer may have less to sell.",
         "The buyer finds another source, makes the part itself, or needs less.",
         "Longer contracts, larger orders, or a part no one else can make.",
         "Shares of revenue in the next annual report, and any mention of shortages."),
    Kind("manufactures", "Chip making", "Its chip customer", "Makes its chips", True, False,
         "A chip factory costs billions, so many designers pay a specialist to make their chips.",
         "Strong chip sales fill the factory. A factory delay or price rise reaches the designer "
         "quickly.",
         "The designer moves work to another factory, or the factory gives others priority.",
         "New designs that only this factory can make, or capacity booked in advance.",
         "Factory capacity, prices for wafers, and events in the region where the factories are."),
    Kind("licenses", "Licensing", "Pays for its technology", "Licenses technology to it", True,
         False,
         "Paying to use a proven design is faster than inventing one.",
         "The owner of the design earns more when the user sells more. A dispute can hurt both.",
         "Court cases, free alternatives, or the user building its own design.",
         "New versions that the user needs, or longer agreements.",
         "Legal cases, renewal dates, and royalty income."),
    Kind("owns", "Control", "Controlled by it", "Controls it", True, False,
         "One company holds enough votes to decide most matters.",
         "The owner's results include the company's. Its choices can help or hurt other holders.",
         "The owner sells shares.",
         "The owner buys more shares.",
         "Share sales by the owner, and deals between the two."),
    Kind("invests", "Investment", "Partly owned by it", "Owns part of it", True, False,
         "A stake can bring a return, and closer cooperation.",
         "The stake gains or loses value with the company, which can move the investor's profit "
         "without any change in its own business.",
         "The investor sells, or new shares make its slice smaller.",
         "The investor adds money, or the two sign business deals as well.",
         "Gains and losses on investments, which can hide how the main business is doing."),
    Kind("partners", "Joint work", "Works with it", "Works with it", True, True,
         "Products from the two have to work together.",
         "A delay on one side can hold up products on the other.",
         "Either side works more closely with a rival.",
         "Products launched together.",
         "New product dates on both sides."),
    Kind("competes", "Competition", "Competitor", "Competitor", False, True,
         "Both want the same customers. No money passes between them because of this.",
         "One may gain what the other loses. In a growing market, both can grow at once.",
         "One leaves the market, or they serve different customers.",
         "One enters more of the other's markets.",
         "Prices, profit margins, and which products customers choose."),
)}  # fmt: skip
