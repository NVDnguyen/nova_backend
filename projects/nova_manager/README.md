ffmpeg -video_size 1280x720 -framerate 30 -f x11grab -i :0.0 /home/nvd/Documents/nova_manager/screen.mp4


pkill ffmpeg
Please install the package
gstreamer-plugin-pipewire

You are using a non-X11 window system (e.g. Wayland) which is currently not supported by SimpleScreenRecorder. Several features will most likely not work properly. In order to solve this, you should log out, choose a X11/Xorg session at the login screen, and then log back in.