"""Every text the panel shows, in Portuguese (the only place with Portuguese strings in src/)."""

NODE_NAMES = {1: "va-a", 2: "va-b", 3: "va-c", 4: "va-d", 5: "or-a", 6: "or-b", 7: "or-c", 8: "or-d"}
REGION_NAMES = {"us-east-1": "Virgínia", "us-west-2": "Oregon"}

CLOCK = "relógio"
ARRIVALS = "chegada"
QUEUE = "fila"
HELD = "retidos FIFO"
DELIVERED = "entrega"
BALANCE = "saldo"
MISSING = "faltam"
CONVERGED = "convergiram"
DIVERGED = "divergiram"
VERDICT = "veredito"
IN_CS = "na região crítica"
NAIVE_TITLE = "sem ordenação"
TOM_TITLE = "ordem total"
MODE_NAMES = {"naive": NAIVE_TITLE, "tom": TOM_TITLE}  # code names -> what the audience reads
REPLAY_TITLE = "reprodução"


def region_of(node: int) -> str:
    """Region name shown for a node (1-4 Virginia, 5-8 Oregon)."""
    return REGION_NAMES["us-east-1"] if node <= 4 else REGION_NAMES["us-west-2"]
