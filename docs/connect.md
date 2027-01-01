# Choose Your Connection

Your PC and the robot need a way to talk to each other. MARPY offers two, and this page helps you pick one. You can switch later: it only means flashing the robot's ESP32 again.

<img src="images/fig_connection_options.svg" width="780" alt="Option A: the PC connects by USB to a dongle, which talks to the robot by direct radio. Option B: the PC and the robot both connect to a WiFi router."/>

## The two options

| | A: USB dongle | B: WiFi |
|---|---|---|
| **Extra hardware** | One small ESP32 board that plugs into your PC (about $8) | None |
| **Network needed** | None. It works anywhere. | A 2.4 GHz WiFi network or phone hotspot |
| **Setup** | Flash two boards, then pair them once by holding them together | Type your WiFi name, password and PC address into the firmware |
| **When you move to another network** | Nothing to do | Flash the robot again with the new details |
| **Extra program on the PC** | None. The launch file handles it. | The micro-ROS agent, in its own terminal |
| **What you learn** | How a small radio protocol works | How micro-ROS connects a microcontroller to ROS 2 |
| **Status** | New. Not yet tried on real hardware. | Tested on the real robot |

> [!IMPORTANT]
> The dongle is the newest part of MARPY. Its firmware and PC software pass their automated tests, but **nobody has run it on real hardware yet**, and the recommended dongle board is not final. If you want the path that is known to work today, choose WiFi.

## Which one should I pick?

```mermaid
flowchart TD
    start(["Which connection?"]) --> q1{"Do you want the path that is<br/>already tested on a real robot?"}
    q1 -- "Yes" --> wifi["<b>B: WiFi</b>"]
    q1 -- "I am happy to try something new" --> q2{"Is a 2.4 GHz WiFi network<br/>always available where you<br/>will use the robot?"}
    q2 -- "No (classroom, club, outdoors)" --> dongle["<b>A: USB dongle</b>"]
    q2 -- "Yes" --> q3{"Do you mind buying<br/>one more small board?"}
    q3 -- "No" --> dongle
    q3 -- "Yes" --> wifi
    dongle --> dguide["Follow the<br/>USB Dongle guide"]
    wifi --> wguide["Follow Firmware Setup,<br/>then First Drive"]
```

## What stays the same

Whichever you choose, the rest of MARPY does not change:

- The robot's hardware and wiring are identical.
- Your PC sees the same ROS 2 topics: `/cmd_vel`, `/joint_states`, `/imu` and `/odom`.
- RViz, the keyboard teleop, the [exercises](learn.md) and your own nodes work the same way.
- The [simulation](simulation.md) needs neither.

## Next step

- **A: USB dongle.** Go to the [USB Dongle guide](dongle.md).
- **B: WiFi.** Go to [Firmware Setup](firmware-setup.md), then [PC Setup](ros2-setup.md) and [First Drive](first-drive.md).
