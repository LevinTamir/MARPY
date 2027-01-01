# PC Setup

This guide prepares your PC. At the end you will have ROS 2 installed and the MARPY software built, ready for the [simulation](simulation.md) or the [real robot](first-drive.md). You only do this once.

New to the words used here (workspace, package, node)? They are explained in [How MARPY Works](concepts.md#ros-2-in-five-minutes).

## What you need

- A PC running **Ubuntu 24.04**. ROS 2 Jazzy is built for this Ubuntu version. These guides have not been tested on other versions, on Windows (WSL), on macOS or in a virtual machine.
- An internet connection and several gigabytes of free disk space
- Permission to use `sudo`

Every command in these guides is typed into a **terminal**. Press `Ctrl+Alt+T` to open one.

## 1. Install ROS 2 Jazzy

Follow the official guide: [Install ROS 2 Jazzy on Ubuntu](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html).

When that guide gives you a choice, install the **desktop** version and the development tools:

```bash
sudo apt install ros-jazzy-desktop ros-dev-tools
```

The desktop version includes RViz, and `ros-dev-tools` includes `colcon` and `rosdep`, which you need below.

## 2. Make ROS 2 available in every terminal

A terminal only knows about ROS 2 after you **source** its setup file. Add that step to your `~/.bashrc` file so it happens in every new terminal:

```bash
echo "source /opt/ros/jazzy/setup.bash" >> ~/.bashrc
source ~/.bashrc
```

Check that it worked:

```bash
printenv ROS_DISTRO
```

You should see `jazzy`.

## 3. Download the MARPY workspace

```bash
cd ~
git clone https://github.com/LevinTamir/MARPY.git marpy_ws
cd ~/marpy_ws
```

This creates the folder `~/marpy_ws`. The guides assume this location. If you do not have `git`, install it with `sudo apt install git`.

## 4. Install the packages MARPY depends on

`rosdep` reads the MARPY packages and installs everything they need, including the Gazebo simulator.

```bash
sudo rosdep init
rosdep update
cd ~/marpy_ws
rosdep install --from-paths src --ignore-src -r -y
```

If `sudo rosdep init` says the file already exists, that is fine. Continue with the next line.

Then install the keyboard driving tool, in case your ROS 2 installation does not include it:

```bash
sudo apt install ros-jazzy-teleop-twist-keyboard
```

## 5. Build the workspace

```bash
cd ~/marpy_ws
colcon build --symlink-install
```

You should see this at the end:

```
Summary: 4 packages finished
```

`colcon` creates three new folders in `~/marpy_ws`: `build`, `install` and `log`. You never edit these.

## 6. Make the workspace available in every terminal

Like ROS 2 itself, your workspace must be sourced before a terminal can find the MARPY packages:

```bash
echo "source ~/marpy_ws/install/setup.bash" >> ~/.bashrc
source ~/.bashrc
```

Check that it worked:

```bash
ros2 pkg list | grep marpy
```

You should see:

```
marpy_bringup
marpy_cam_bridge
marpy_description
marpy_localization
```

> [!TIP]
> If a command later fails with `Package 'marpy_...' not found`, the terminal has not sourced the workspace. Run `source ~/marpy_ws/install/setup.bash` and try again.

## 7. Install Docker (real robot over WiFi only)

You can skip this step if you only want the simulation, or if you use the [USB dongle](dongle.md).

The real robot needs a helper program on the PC, the [micro-ROS agent](concepts.md#micro-ros-and-the-agent). The simplest way to run it is with Docker, which downloads and runs it in one command without installing anything else.

1. Install Docker by following the official guide: [Install Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/).
2. Allow your user to run Docker without `sudo`:

   ```bash
   sudo usermod -aG docker $USER
   ```

   Log out and log back in for this to take effect.
3. Download the agent now, so the first drive does not have to wait for it:

   ```bash
   docker pull microros/micro-ros-agent:jazzy
   ```

## After you change the code

The `--symlink-install` option makes the built workspace point back at the files in `src/`. When you edit an existing file, such as a Python node or a launch file, the change takes effect the next time you start it. When you add a new file or a new package, build again:

```bash
cd ~/marpy_ws
colcon build --symlink-install
```

## Next step

- **Simulation:** go to [Simulation](simulation.md).
- **Real robot:** go to [Choose Your Connection](connect.md).

## Advanced: the development container

The `docker/` folder also contains a full ROS 2 development environment, meant for people who prefer not to install ROS 2 on their PC.

It comes with ROS 2 Jazzy, Gazebo and everything MARPY depends on already installed. From the repository folder:

```bash
cd docker
env UID=$(id -u) GID=$(id -g) docker compose up -d --build   # build and start (the first time takes a while)
docker exec -it marpy_ws bash                            # open a terminal inside the container
```

Inside the container, build the workspace as in step 5. The `src/` folder is shared with your PC, so you can keep editing the files with your usual editor.

> [!NOTE]
> The container has been built and started in testing, but the full simulation has not been tried inside it yet. If you run into problems, use the native installation above.
