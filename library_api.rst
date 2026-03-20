Python library and class API
============================

.. raw:: html

   <div class="lang-switch">
     <a class="lang-chip active" href="../en/library_api.html">English</a>
     <a class="lang-chip" href="../ko/library_api.html">한국어</a>
   </div>

.. raw:: html

   <div class="hero">
     <div class="hero-eyebrow">Python API</div>
     <h2>Use the same observed paths in scripts, HMIs, services, and internal tools</h2>
     <p class="lead">The library offers a high-level class for fast adoption and a lower-level class for teams that want more direct control over subscriptions, message history, or debug export.</p>
   </div>

Two layers are available.

``ClientInterfaceAPI``
   The easiest entry point when you want to pass an IP address and start reading values quickly.

``URClient``
   The lower-level class for detailed lifecycle control, message inspection, subscriptions, and advanced usage.

High-level pattern: ``ClientInterfaceAPI``
------------------------------------------

This is the recommended starting point for most partner integrations.

.. code-block:: python

   from ur_client import ClientInterfaceAPI

   with ClientInterfaceAPI(
       host="192.168.0.10",
       interface_name="primary_ro",
       error_db_path="ur_error_codes.sqlite3",
   ) as api:
       api.wait_until_ready(timeout=5.0, minimum_packet_count=1)

       values = api.get_values(
           "robot.mode",
           "robot.safety_mode",
           "tcp.pose.x",
           "tcp.pose.y",
           "tcp.pose.z",
           "errors.latest.error_code",
           "errors.latest.description",
       )
       print(values)

This style works well for service tools, data collectors, compact HMIs, and partner demos.

Reading one value or several values
-----------------------------------

Use ``read()`` when you want a single path and ``read_many()`` or ``get_values()`` when you want an explicit group.

.. code-block:: python

   robot_mode = api.read("robot.mode")
   pose_z = api.read("tcp.pose.z")

   selected = api.read_many(
       "robot.mode",
       "robot.safety_mode",
       "tcp.pose.x",
       "tcp.pose.y",
       "tcp.pose.z",
   )

A practical guideline is to keep your own application-level field set small and deliberate.

Working with snapshots
----------------------

A snapshot is useful when your product prefers one structured pull instead of many individual reads.

.. code-block:: python

   snapshot = api.snapshot()
   robot_block = snapshot["values"]["robot"]
   error_block = snapshot["values"]["errors"]

   print(robot_block)
   print(error_block)

Watching values over time
-------------------------

``watch()`` provides an easy iterator interface for periodic observation.

.. code-block:: python

   for item in api.watch(
       "robot.mode",
       "tcp.pose.x",
       "errors.latest.error_code",
       interval=0.5,
   ):
       print(item)

This is a good fit for lightweight background tasks that forward the data to another layer.

Looking up errors
-----------------

The API makes live or historical error-code resolution straightforward.

.. code-block:: python

   latest = api.latest_error_details()
   print(latest)

   info = api.lookup_error("C154A")
   if info:
       print(info["error_code"])
       print(info["description"])
       print(info["explanation"])
       print(info["suggestion"])

Lower-level pattern: ``URClient``
---------------------------------

Use the lower-level class when you want direct access to message history, subscriptions, or more explicit lifecycle control.

.. code-block:: python

   from ur_client import AppSettings, URClient

   settings = AppSettings(
       host="192.168.0.10",
       interface_name="primary_ro",
       error_db_path="ur_error_codes.sqlite3",
   )

   client = URClient(settings)
   client.start()
   try:
       client.wait_until_connected(timeout=5.0)
       client.wait_for_packets(minimum_packet_count=1, timeout=5.0)

       print(client.read("robot.mode"))
       print(client.messages(limit=5))
   finally:
       client.close()

Subscription callbacks
----------------------

``URClient`` also supports callbacks for packet updates.

.. code-block:: python

   def on_packet(updated_client, packet_event):
       print(updated_client.packet_count, packet_event.get("category"))

   client.subscribe(on_packet)
   client.start()

This is useful when you want the library to notify your own event bridge or internal message bus.

Choosing between the two classes
--------------------------------

.. list-table:: Which class should you start with?
   :header-rows: 1
   :widths: 28 32 40

   * - Class
     - Best for
     - Typical reason to choose it
   * - ``ClientInterfaceAPI``
     - Most partner applications
     - Minimal setup and a direct value-reading workflow.
   * - ``URClient``
     - Detailed integration layers
     - Subscriptions, message history, debug export, and finer lifecycle control.

Public API reference
--------------------

.. autoclass:: ur_client.ClientInterfaceAPI
   :members: connect, start, stop, close, wait_until_ready, wait_until_connected, wait_for_packet, wait_for_packets, wait_for_update, read, get, read_many, get_values, keys, values, flat_values, meta, snapshot, get_snapshot, messages, latest_message, latest_error_code, lookup_error, latest_error_details, latest_message_error_details, latest_raw_error_details, get_variable, subscribe, unsubscribe, watch, watch_values, get_robot_state

.. autoclass:: ur_client.AppSettings
   :members:

.. autoclass:: ur_client.URClient
   :members: start, stop, close, wait_until_connected, wait_for_packets, wait_for_update, read, get, read_many, keys, values, flat_values, snapshot, messages, latest_message, latest_key_message, latest_code_message, latest_nonzero_code_message, latest_detected_error_message, latest_popup_message, latest_error_details, latest_message_error_details, latest_raw_error_details, lookup_error, search_errors, messages_with_code, get_variable, subscribe, unsubscribe, watch, export_debug_bundle
