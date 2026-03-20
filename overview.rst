Project overview
================

.. raw:: html

   <div class="lang-switch">
     <a class="lang-chip active" href="../en/overview.html">English</a>
     <a class="lang-chip" href="../ko/overview.html">한국어</a>
   </div>

.. raw:: html

   <div class="hero">
     <div class="hero-eyebrow">Overview</div>
     <h2>A compact partner example for monitoring, data acquisition, and error interpretation</h2>
     <p class="lead">This repository is intentionally small, but it is designed to help partners move from protocol curiosity to usable application code.</p>
   </div>

This project combines three complementary views of the same robot communication stream:

- a **desktop application** for live exploration,
- a **single-file Python library** for integration work,
- a **local error database** that converts detected codes into readable operator text.

It is not an official Universal Robots deliverable. Instead, it is a partner example that helps teams understand what arrives through the Client Interface family and how to reuse that information in their own software.

.. figure:: ../_static/images/screenshots/api-flow.png
   :alt: Partner example architecture and API flow diagram
   :class: screenshot
   :align: center

   The project sits between the selected Client Interface endpoint and the partner-facing layers that consume the data.

Where this repository fits
--------------------------

A helpful way to think about the repository is this:

- the **Client Interface** is the input stream you want to observe,
- `ur_client.py` is the compact bridge that turns binary packets into usable values,
- `app.py` is the human-facing view for discovery and review,
- `ClientInterfaceAPI` and `URClient` are the code-facing entry points,
- `ur_error_codes.sqlite3` is the explanation layer for detected errors.

This makes the repository useful for both learning and integration. A team can begin with the GUI, decide which paths matter, and then move those same paths into Python code.

Who this is for
---------------

.. grid:: 2
   :gutter: 3

   .. grid-item-card:: Partner HMI teams
      :class-card: sd-shadow-sm

      Teams that need readable live values and operator-facing error text instead of raw packet data.

   .. grid-item-card:: Service and diagnostics tools
      :class-card: sd-shadow-sm

      Teams that want to inspect robot messages, connection state, and error meaning during commissioning or support work.

   .. grid-item-card:: Internal integration utilities
      :class-card: sd-shadow-sm

      Small services, bridges, or collectors that need a compact Python API rather than a large framework.

   .. grid-item-card:: Training and partner enablement
      :class-card: sd-shadow-sm

      Groups that need a concrete example to explain how Client Interface data becomes reusable application data.

Repository structure
--------------------

.. list-table:: Compact repository layout
   :header-rows: 1
   :widths: 18 42 40

   * - File or folder
     - What it contains
     - Why it matters
   * - ``app.py``
     - The desktop monitor
     - Lets people inspect live data, messages, and error details without writing code first.
   * - ``ur_client.py``
     - Parser, state model, class API, and lookup logic
     - Keeps the implementation compact and easy to review.
   * - ``ur_error_codes.sqlite3``
     - Local error description database
     - Makes the project practical even in isolated environments.
   * - ``example_api.py``
     - Ready-to-run integration examples
     - Gives partners a short path from discovery to reuse.
   * - ``docs/``
     - Bilingual Sphinx manuals
     - Supports GitHub sharing, onboarding, and handover.

Design principles
-----------------

The project deliberately follows a few practical principles.

Readable path-based access
   Values are exposed through stable paths such as ``robot.mode`` or ``tcp.pose.x`` so that application code can focus on meaning rather than packet layout.

One small core library
   The runtime logic is concentrated in a single Python file, which makes it easier to review, share, and adapt in environments where large package trees are undesirable.

The app and the API are both first-class
   The GUI is ideal for people. The class API is ideal for partner software. The project keeps both because those two needs appear together in real deployments.

Error meaning belongs near the data
   A detected code is more useful when it is immediately paired with a description, an explanation, and a suggestion.

How to approach the project
---------------------------

A practical partner workflow is usually:

1. connect with the desktop app,
2. confirm that packets are arriving,
3. inspect the fields and messages that matter for your machine,
4. note the value paths you want to keep,
5. reuse those paths in ``ClientInterfaceAPI`` or ``URClient``.

That sequence reduces guesswork and keeps the integration contract clear.

What you can expect to read
---------------------------

Depending on the selected profile and the messages produced by the controller, the repository can expose:

- robot mode and safety mode,
- TCP pose,
- per-joint values,
- selected robot messages,
- program-related values such as global variable updates,
- detected error codes and resolved error details.

The exact set is driven by the packets that the controller actually sends, which is why the live application is such an important part of the learning workflow.
