#!/usr/bin/env python3
"""Drain an Azure Service Bus dead-letter queue.

Invoked by playbooks/sre/purge-service-bus-dlq.yml. The connection string is
passed via an environment variable (never on the command line / argv) so it
does not leak into the process table or Rundeck logs.

Receives and completes (discards) every message currently in the DLQ of a queue
or topic-subscription, printing a count summary. Idempotent: a second run on an
empty DLQ simply reports 0 purged.
"""
from __future__ import annotations

import argparse
import os
import sys

try:
    from azure.servicebus import ServiceBusClient, ServiceBusSubQueue
except ImportError:
    sys.exit("azure-servicebus is required: pip install azure-servicebus")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Drain a Service Bus DLQ.")
    p.add_argument("--conn-str-env", required=True,
                   help="Name of the env var holding the SB connection string.")
    p.add_argument("--entity", required=True, help="Queue or subscription name.")
    p.add_argument("--entity-type", choices=["queue", "subscription"],
                   default="queue")
    p.add_argument("--topic", default="", help="Topic name (subscriptions only).")
    p.add_argument("--max-batch", type=int, default=100)
    return p.parse_args()


def main() -> int:
    args = parse_args()
    conn_str = os.environ.get(args.conn_str_env)
    if not conn_str:
        sys.exit(f"Connection string env var {args.conn_str_env} is empty.")

    purged = 0
    with ServiceBusClient.from_connection_string(conn_str) as client:
        if args.entity_type == "queue":
            receiver = client.get_queue_receiver(
                queue_name=args.entity,
                sub_queue=ServiceBusSubQueue.DEAD_LETTER,
            )
        else:
            if not args.topic:
                sys.exit("--topic is required for subscription entity-type.")
            receiver = client.get_subscription_receiver(
                topic_name=args.topic,
                subscription_name=args.entity,
                sub_queue=ServiceBusSubQueue.DEAD_LETTER,
            )

        with receiver:
            while True:
                batch = receiver.receive_messages(
                    max_message_count=args.max_batch, max_wait_time=5
                )
                if not batch:
                    break
                for msg in batch:
                    receiver.complete_message(msg)
                    purged += 1

    print(f"purged {purged} dead-lettered messages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
