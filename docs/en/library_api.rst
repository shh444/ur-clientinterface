Python library and class API
============================

.. raw:: html

   <div class="lang-switch">
     <a class="lang-chip active" href="../en/library_api.html">English</a>
     <a class="lang-chip" href="../ko/library_api.html">한국어</a>
   </div>

The library offers two layers.

``ClientInterfaceAPI``
   The high-level class for scripts, services, demos, and internal business logic.

``URClient``
   The lower-level class for teams that want direct access to subscriptions, message history, and more detailed lifecycle control.

High-level class: ``ClientInterfaceAPI``
----------------------------------------

The simplest way to embed the project is to pass the robot IP address directly to ``ClientInterfaceAPI``.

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

Reading single values or groups of values
-----------------------------------------

Use ``read()`` for one path and ``read_many()`` or ``get_values()`` for several paths at once.

.. code-block:: python

   robot_mode = api.read("robot.mode")
   z_value = api.read("tcp.pose.z")

   selected = api.read_many(
       "robot.mode",
       "robot.safety_mode",
       "tcp.pose.x",
       "tcp.pose.y",
       "tcp.pose.z",
   )

Watching values over time
-------------------------

When you want a simple iterator that produces refreshed values, use ``watch()``.

.. code-block:: python

   for item in api.watch(
       "robot.mode",
       "errors.latest.error_code",
       interval=0.5,
   ):
       print(item)

This is often enough for service tools, dashboards, or periodic data forwarding.

Snapshot-style access
---------------------

If you want a single structured snapshot, use ``snapshot()``.

.. code-block:: python

   snapshot = api.snapshot()
   print(snapshot["robot"])
   print(snapshot["errors"])

Error lookup from live data
---------------------------

The API can resolve the latest detected error directly.

.. code-block:: python

   latest_code = api.latest_error_code()
   details = api.latest_error_details()
   print(latest_code)
   print(details)

You can also look up a code explicitly.

.. code-block:: python

   info = api.lookup_error("C204A7")
   print(info["error_code"])
   print(info["description"])
   print(info["explanation"])
   print(info["suggestion"])

Lower-level class: ``URClient``
-------------------------------

Use ``URClient`` when you want more direct lifecycle control or custom subscription logic.

.. code-block:: python

   from ur_client import AppSettings, URClient

   settings = AppSettings(
       host="192.168.0.10",
       interface_name="primary",
       error_db_path="ur_error_codes.sqlite3",
   )

   client = URClient(settings)
   client.start()

   try:
       client.wait_until_connected(5.0)
       client.wait_for_packets(minimum_packet_count=1, timeout=5.0)
       print(client.read("robot.mode"))
       print(client.messages(limit=5))
   finally:
       client.close()

Convenience properties
----------------------

Both the high-level and lower-level layers expose convenience properties for common needs.

- ``robot_mode``
- ``safety_mode``
- ``tcp_pose``
- ``joint_positions``
- ``global_variables``
- ``latest_key_message``
- ``latest_error``

Public API reference
--------------------

.. autoclass:: ur_client.ClientInterfaceAPI
   :members: connect, start, stop, close, wait_until_ready, wait_until_connected, wait_for_packet, wait_for_packets, wait_for_update, read, get, read_many, get_values, keys, values, flat_values, meta, snapshot, get_snapshot, messages, latest_message, latest_error_code, lookup_error, latest_error_details, latest_message_error_details, latest_raw_error_details, get_variable, watch, watch_values, get_robot_state

.. autoclass:: ur_client.AppSettings
   :members:

.. autoclass:: ur_client.URClient
   :members: start, stop, close, wait_until_connected, wait_for_packets, wait_for_update, read, get, read_many, keys, values, flat_values, snapshot, messages, latest_message, latest_error_details, lookup_error, get_variable, subscribe, unsubscribe, watch
