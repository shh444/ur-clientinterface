Python 라이브러리와 클래스 API
===============================

.. raw:: html

   <div class="lang-switch">
     <a class="lang-chip" href="../en/library_api.html">English</a>
     <a class="lang-chip active" href="../ko/library_api.html">한국어</a>
   </div>

라이브러리는 두 단계로 구성되어 있습니다.

``ClientInterfaceAPI``
   스크립트, 서비스, 데모, 내부 비즈니스 로직에 붙이기 쉬운 상위 클래스입니다.

``URClient``
   구독, lifecycle 제어, 세부 메시지 처리가 더 필요한 팀을 위한 하위 클래스입니다.

상위 클래스: ``ClientInterfaceAPI``
-----------------------------------

가장 쉬운 방법은 로봇 IP를 바로 넘겨서 ``ClientInterfaceAPI``를 만드는 것입니다.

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

개별 값과 여러 값을 읽는 방법
-----------------------------

하나만 읽을 때는 ``read()``, 여러 개를 한 번에 읽을 때는 ``read_many()`` 또는 ``get_values()``를 사용합니다.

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

주기적으로 값을 보는 방법
------------------------

간단한 iterator 형태가 필요할 때는 ``watch()``가 편합니다.

.. code-block:: python

   for item in api.watch(
       "robot.mode",
       "errors.latest.error_code",
       interval=0.5,
   ):
       print(item)

서비스 툴, 대시보드, 주기적 전달 로직에 잘 맞는 방식입니다.

스냅샷 형태로 읽기
-----------------

전체 구조를 한 번에 보고 싶으면 ``snapshot()``을 사용합니다.

.. code-block:: python

   snapshot = api.snapshot()
   print(snapshot["robot"])
   print(snapshot["errors"])

라이브 에러 조회
---------------

최근 감지된 에러를 직접 읽을 수 있습니다.

.. code-block:: python

   latest_code = api.latest_error_code()
   details = api.latest_error_details()
   print(latest_code)
   print(details)

특정 코드를 직접 조회하는 것도 가능합니다.

.. code-block:: python

   info = api.lookup_error("C204A7")
   print(info["error_code"])
   print(info["description"])
   print(info["explanation"])
   print(info["suggestion"])

하위 클래스: ``URClient``
-------------------------

더 세밀한 lifecycle 제어나 custom subscription이 필요하면 ``URClient``를 사용합니다.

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

편의 property
-------------

상위/하위 두 계층 모두 자주 쓰는 값에 대한 편의 property를 제공합니다.

- ``robot_mode``
- ``safety_mode``
- ``tcp_pose``
- ``joint_positions``
- ``global_variables``
- ``latest_key_message``
- ``latest_error``

공개 API 레퍼런스
-----------------

.. autoclass:: ur_client.ClientInterfaceAPI
   :members: connect, start, stop, close, wait_until_ready, wait_until_connected, wait_for_packet, wait_for_packets, wait_for_update, read, get, read_many, get_values, keys, values, flat_values, meta, snapshot, get_snapshot, messages, latest_message, latest_error_code, lookup_error, latest_error_details, latest_message_error_details, latest_raw_error_details, get_variable, watch, watch_values, get_robot_state

.. autoclass:: ur_client.AppSettings
   :members:

.. autoclass:: ur_client.URClient
   :members: start, stop, close, wait_until_connected, wait_for_packets, wait_for_update, read, get, read_many, keys, values, flat_values, snapshot, messages, latest_message, latest_error_details, lookup_error, get_variable, subscribe, unsubscribe, watch
