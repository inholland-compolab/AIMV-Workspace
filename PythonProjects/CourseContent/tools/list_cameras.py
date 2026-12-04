import cv2

def list_ports():
    """
    Test the ports and returns a tuple with the available ports and the ones that are working.
    """
    non_working_ports = []
    dev_port = 0
    working_ports = []
    available_ports = []
    while len(non_working_ports) < 6:  # if there are more than 5 non working ports stop the testing.
        camera = cv2.VideoCapture(dev_port)
        if not camera.isOpened():
            non_working_ports.append(dev_port)
            print("Port %s is not working." % dev_port)
        else:
            is_reading, img = camera.read()
            w = camera.get(3)
            h = camera.get(4)
            if is_reading:
                print("Port %s is working and reads images (%s x %s)" % (dev_port, h, w))
                working_ports.append(dev_port)
            else:
                print("Port %s for camera ( %s x %s) is present but does not reads." % (dev_port, h, w))
                available_ports.append(dev_port)
        dev_port += 1
    return available_ports, working_ports, non_working_ports

if __name__ == '__main__':
    list_ports()

# import pythoncom
# import win32com.client
#
# def get_webcams_directshow():
#     pythoncom.CoInitialize()
#     try:
#         system_devices = win32com.client.gencache.EnsureDispatch("WbemScripting.SWbemLocator")
#         wmi_service = system_devices.ConnectServer(".", "root\\cimv2")
#         webcams = wmi_service.ExecQuery(
#             "SELECT * FROM Win32_PnPEntity WHERE (PNPClass = 'Image' OR PNPClass = 'Camera' OR Description LIKE '%Camera%' OR Description LIKE '%Webcam%')"
#         )
#         webcam_list = []
#         for webcam in webcams:
#             try:
#                 name = webcam.Properties_('Name').Value
#                 if name:
#                     webcam_list.append(name)
#             except:
#                 pass
#     finally:
#         pythoncom.CoUninitialize()
#     return webcam_list
#
# webcam_list = get_webcams_directshow()
# print(webcam_list)