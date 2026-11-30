"""Checks + context for each piece of evidence. Each one is a graph query, no LLM.

  proof           the messages a fact came from (newest first)
  slot_timeline   every value a slot has had, oldest -> newest ("camera: a7iii, a7iv")
  replies         which viewer message your message was answering, and who said it
"""
from typing import Dict, List


def proof(store, fid: int, limit: int = 3) -> List[Dict]:
    return store.rows("MATCH (f:Fact {id: $id})-[:SUPPORTED_BY]->(m:Message) "
                      "RETURN m.id AS id, m.text AS text, m.channel AS channel, m.said_at AS said_at "
                      f"ORDER BY m.said_at DESC LIMIT {int(limit)}", {"id": int(fid)})


def slot_timeline(store, slot: str) -> List[Dict]:
    return store.rows("MATCH (f:Fact) WHERE f.slot = $s AND f.said_at >= 0 "
                      "RETURN f.id AS id, f.value AS value, f.said_at AS said_at ORDER BY said_at", {"s": slot})


def replies(store, msg_ids: List[int]) -> List[Dict]:
    if not msg_ids:
        return []
    return store.rows("MATCH (m:Message)-[r:REPLIED_TO]->(v:Message)-[:SAID_BY]->(p:Person) WHERE m.id IN $ids "
                      "RETURN m.id AS mine, v.id AS id, v.text AS text, p.id AS who, r.secs AS secs",
                      {"ids": [int(i) for i in msg_ids]})
