FROM osrf/ros:jazzy-desktop

ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-lc"]

# Dev tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    git build-essential python3-pip python3-colcon-common-extensions \
    python3-vcstool python3-serial ros-dev-tools sudo xauth \
    ros-jazzy-teleop-twist-keyboard \
 && rm -rf /var/lib/apt/lists/*

# ---------- Workspace dependencies ----------
# Install everything the packages in src/ declare in their package.xml
# (Gazebo, xacro, OpenCV, ...), so `colcon build` and the launch files work
# straight away inside the container.
COPY src /tmp/marpy_src
RUN apt-get update \
 && rosdep update --rosdistro "${ROS_DISTRO}" \
 && rosdep install --from-paths /tmp/marpy_src --ignore-src -y \
 && rm -rf /tmp/marpy_src /var/lib/apt/lists/*

# ---------- Non-root user ----------
# The user inside the container gets the same UID/GID as you on the host
# (docker-compose passes them in), so files created in the mounted src/
# folder stay owned by you.
ARG USERNAME=robot
ARG UID=1000
ARG GID=1000

# Ubuntu 24.04 images ship a default "ubuntu" user that already owns
# UID 1000. Remove it so our user can take that UID.
RUN set -eux; \
    if id ubuntu >/dev/null 2>&1; then userdel -r ubuntu; fi; \
    if ! getent group "${GID}" >/dev/null; then groupadd -g "${GID}" "${USERNAME}"; fi; \
    useradd -m -u "${UID}" -g "${GID}" -s /bin/bash "${USERNAME}"; \
    usermod -aG sudo,dialout,video "${USERNAME}"; \
    echo "${USERNAME} ALL=(ALL) NOPASSWD:ALL" > "/etc/sudoers.d/${USERNAME}"; \
    mkdir -p "/home/${USERNAME}/ws"; \
    chown -R "${UID}:${GID}" "/home/${USERNAME}"; \
    echo "source /opt/ros/${ROS_DISTRO}/setup.bash" >> "/home/${USERNAME}/.bashrc"

WORKDIR /home/${USERNAME}/ws

COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

USER ${USERNAME}
ENTRYPOINT ["/entrypoint.sh"]
CMD ["bash"]
