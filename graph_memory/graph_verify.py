"""Step 5: check every fact before it's shown. Pure rules, each check is one graph query.

  proof     the fact links to at least one of your real messages (or came from the cabinet)
  latest    nothing REPLACES it (it's still true)
  support   said at least min_support times
  conflict  a still-true fact CONTRADICTS it (you've said both)
"""
from typing import Dict, List


def proof(store, fid: int, limit: int = 3) -> List[Dict]:
    return store.rows("MATCH (f:Fact {id: $id})-[:SUPPORTED_BY]->(m:Message) "
                      "RETURN m.id AS id, m.text AS text, m.channel AS channel, m.said_at AS said_at "
                      f"ORDER BY m.said_at DESC LIMIT {int(limit)}", {"id": int(fid)})


def newer_versions(store, fid: int, max_hops: int = 6) -> List[Dict]:
    """Everything that replaced this fact, newest last. The still-true one has valid_to = -1."""
    return store.rows(f"MATCH (o:Fact {{id: $id}})<-[:REPLACES*1..{int(max_hops)}]-(n:Fact) "
                      "RETURN DISTINCT n.id AS id, n.text AS text, n.said_at AS said_at, n.valid_to AS valid_to "
                      "ORDER BY said_at", {"id": int(fid)})


def older_versions(store, fid: int, max_hops: int = 6) -> List[Dict]:
    """What this fact replaced, newest first."""
    return store.rows(f"MATCH (n:Fact {{id: $id}})-[:REPLACES*1..{int(max_hops)}]->(o:Fact) "
                      "RETURN DISTINCT o.id AS id, o.text AS text, o.said_at AS said_at, o.valid_to AS valid_to "
                      "ORDER BY said_at DESC", {"id": int(fid)})


def conflicts(store, fid: int) -> List[Dict]:
    return store.rows("MATCH (f:Fact {id: $id})-[:CONTRADICTS]-(g:Fact) WHERE g.valid_to = -1 "
                      "RETURN DISTINCT g.id AS id, g.text AS text, g.said_at AS said_at", {"id": int(fid)})


def check(store, fact: Dict, min_support: int = 2) -> Dict:
    p = proof(store, fact["id"])
    c = conflicts(store, fact["id"])
    from_cabinet = fact["source"] != "chat"
    return {
        "proof": bool(p) or from_cabinet,
        "latest": fact["valid_to"] == -1,
        "support": fact["support"] >= min_support,
        "conflict": bool(c),
        "proof_rows": p,
        "conflict_rows": c,
    }
