from __future__ import annotations

import time

from ur_client import AppSettings, ClientInterfaceAPI, URClient


ROBOT_IP = "192.168.163.128"
ERROR_DB = "ur_error_codes.sqlite3"


def demo_high_level_api() -> None:
    """Use the easiest class for partner applications.

    Replace ROBOT_IP with your target robot address or with a value from your
    configuration source.
    """
    with ClientInterfaceAPI(
        host=ROBOT_IP,
        interface_name="primary_ro",
        error_db_path=ERROR_DB,
        auto_start=True,
    ) as api:
        api.wait_until_ready(timeout=5.0, minimum_packet_count=1)

        print("=== High-level API ===")
        print("Connected:", api.connected)
        print("Status:", api.status)
        print("Packet count:", api.packet_count)
        print()

        selected = api.get_values(
            "robot.mode",
            "robot.safety_mode",
            "tcp.pose.x",
            "tcp.pose.y",
            "tcp.pose.z",
            "errors.latest.error_code",
            "errors.latest.description",
            "errors.latest.explanation",
            "errors.latest.suggestion",
        )
        for key, value in selected.items():
            print(f"{key}: {value}")

        print("\nWatching live values for 5 updates...")
        for index, item in enumerate(
            api.watch("robot.mode", "tcp.pose.x", "errors.latest.error_code", interval=0.5),
            start=1,
        ):
            print(f"update {index}: {item}")
            if index >= 5:
                break
            time.sleep(0.05)

        print("\nLatest resolved error details:")
        print(api.latest_error_details())


def demo_low_level_client() -> None:
    """Use the lower-level class when you want callback subscriptions or
    direct access to message history.
    """
    print("\n=== Lower-level URClient ===")
    settings = AppSettings(
        host=ROBOT_IP,
        interface_name="primary_ro",
        error_db_path=ERROR_DB,
    )

    client = URClient(settings)

    def on_packet(updated_client: URClient, packet_event: dict) -> None:
        category = packet_event.get("category") or packet_event.get("message_type_name")
        print(f"callback -> packet #{updated_client.packet_count}: {category}")

    client.subscribe(on_packet)
    client.start()
    try:
        client.wait_until_connected(timeout=5.0)
        client.wait_for_packets(minimum_packet_count=2, timeout=5.0)

        print("robot.mode:", client.read("robot.mode"))
        print("tcp.pose.x:", client.read("tcp.pose.x"))
        print("latest error:", client.latest_error_details())
        print("recent messages:")
        for item in client.messages(limit=5):
            print("-", item.get("received_at"), item.get("category"), item.get("detected_error_code"))
    finally:
        client.unsubscribe(on_packet)
        client.close()


if __name__ == "__main__":
    demo_high_level_api()
    # Uncomment when you want to inspect the lower-level callback workflow.
    # demo_low_level_client()
