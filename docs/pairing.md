# Pairing

Pairing is how a MARPY robot, or its camera, gets to know a [USB dongle](dongle.md). It works like pairing Bluetooth headphones with a phone: you do it once, both sides remember each other, and from then on they connect by themselves.

Pairing only applies to the dongle. If you use [WiFi](connect.md), you can skip this page.

> [!IMPORTANT]
> **Status: not yet tried on real hardware.** Pairing is implemented and covered by automated tests on the PC side, but it has not been run on real boards yet.

## The short version

1. Plug the dongle into the PC.
2. Switch on the robot and hold it within about 20 cm of the dongle.
3. Run `ros2 launch marpy_bringup marpy.launch.py`. A new dongle starts pairing by itself.
4. Wait for `Paired robot ...` in the terminal.

## Which situation are you in?

```mermaid
flowchart TD
    start(["I want to pair"]) --> q1{"Is the dongle new,<br/>never paired?"}
    q1 -- "Yes" --> auto["Just launch MARPY.<br/>Pairing starts by itself."]
    q1 -- "No" --> q2{"What changed?"}
    q2 -- "New or replaced robot ESP32,<br/>a second robot, or a camera" --> manual["Run the pair command<br/>and hold the new board close"]
    q2 -- "I replaced the dongle" --> newdongle["Nothing special. The new dongle<br/>pairs on first launch."]
    q2 -- "I want a clean start" --> forget["Run the pair command<br/>with --forget"]
```

| Situation | What to do |
|-----------|------------|
| First time, new dongle | `ros2 launch marpy_bringup marpy.launch.py` with the robot held close |
| You replaced the robot's ESP32, or you are adding a second robot or a camera | Stop the launch file and run `ros2 run marpy_dongle pair`. Hold the new board close to the dongle. |
| You want to pair without stopping the launch file | `ros2 service call /marpy_dongle/pair std_srvs/srv/Trigger` |
| You replaced the dongle | Nothing special. A new dongle pairs on first launch. The robot accepts a new dongle once it has not heard its old one for ten seconds, so keep the old dongle unplugged. |
| You want the dongle to forget every board it knows | `ros2 run marpy_dongle pair --forget` |

## What happens during pairing

You do not need to know this to pair, but it shows why the steps are what they are.

```mermaid
sequenceDiagram
    participant PC as Your PC
    participant D as Dongle
    participant R as Robot (not paired yet)

    Note over R: Hops across the radio channels,<br/>asking "does any dongle want me?"
    PC->>D: Start pairing (60 seconds)
    R-->>D: Pairing request
    Note over D: Is the signal very strong?<br/>Only a board held close passes.
    D-->>R: Yes, I am your dongle
    Note over D,R: Each saves the other's address<br/>in its permanent memory
    D->>PC: Paired robot A1B2C3
    loop Five times per second, from now on
        D-->>R: Beacon: "I am here"
    end
    Note over R: Hears its own dongle and<br/>starts exchanging data
```

Three details keep this safe and simple:

- **Pairing only works at very short range.** The dongle ignores a pairing request unless the signal is very strong, which means the board is right next to it. Someone else's robot across the room cannot be paired by accident.
- **Pairing only happens when you ask for it.** Outside the 60-second pairing window, the dongle ignores pairing requests. A brand-new dongle is the one exception: it opens the window by itself on first launch.
- **The pairing is stored on both boards.** It survives switching off and unplugging, so you do not repeat it.

## How you can tell it worked

| Where | What you see |
|-------|--------------|
| Launch terminal | `Paired robot A1B2C3. It is remembered from now on.` then `Robot link is up` |
| Robot serial monitor, before pairing | `not paired yet: put the dongle in pairing mode and hold the robot next to it` |
| Dongle light, on boards that have one | Flickers while the dongle hears the robot. USB stick boards have no status light. |

## Pairing the camera

The optional camera pairs the same way when it runs its dongle build. See [Camera](camera.md#option-a-camera-through-the-dongle).

1. Run `ros2 run marpy_dongle pair`.
2. Power the camera and hold it within about 20 cm of the dongle.
3. Watch the red light on the back of the camera board:

| Camera light | Meaning |
|--------------|---------|
| Blinking | Looking for a dongle to pair with |
| Off | Joining the dongle's private network |
| On | Connected |

To move a camera to another dongle, power it with the old dongle unplugged. After ten seconds it starts asking for a new pairing, and the light blinks again.

## If pairing does not work

| Problem | What to do |
|---------|------------|
| Nothing is found within 60 seconds | Hold the boards closer. Almost touching is fine. Then run the pair command again. |
| The robot never asks to be paired | Connect the robot by USB (battery off) and open the serial monitor. It should print `not paired yet`. If it does not, it is flashed with the WiFi build. Flash the `robot_dongle` build, as in the [USB Dongle guide](dongle.md#2-flash-the-robot). |
| The robot is already paired with another dongle | Unplug the other dongle and wait ten seconds, then pair again. |
| Paired, but `Waiting for a robot...` afterwards | The robot and the dongle must be flashed from the same version of `marpy_firmware`. Flash both again. |

More fixes are in the [USB Dongle guide](dongle.md#if-something-goes-wrong).
