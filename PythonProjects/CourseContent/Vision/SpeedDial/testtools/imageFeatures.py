import numpy as np
import cv2

img = cv2.imread("../media/testFrame.jpg")
cv2.namedWindow("img", cv2.WINDOW_AUTOSIZE)

def get_click_coordinates(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:  # Check for left button click
        print(f"Clicked Coordinates: (X: {x}, Y: {y})")

def resize_show(win_name, image, scale=4, skip_wait=False):
    cv2.imshow(win_name, cv2.resize(image, None, fx=scale, fy=scale))
    if skip_wait:
        return
    cv2.waitKey(0)
    cv2.destroyAllWindows()

def test_window_coordinates():
    get_window_coordinates(img)

def get_window_coordinates(frame):
    cv2.setMouseCallback('img', get_click_coordinates)

    while True:
        # cv2.imshow('img', img)
        resize_show("img", frame, skip_wait=True)
        if cv2.waitKey(1) & 0xFF == 27:  # 27 is the ESC key
            break

    # Clean up
    cv2.destroyAllWindows()

def point_in_circle(point, center, radius):
    distance = np.sqrt((point[0] - center[0]) ** 2 + (point[1] - center[1]) ** 2)
    return distance <= radius

def test_point_in_circle():
    # Count how many rectangle points are inside the circle
    points_inside = 0
    for point in rect_points:
        if point_in_circle(point, circle_center, circle_radius):
            points_inside += 1

    # Check if two or more points are inside the circle
    if points_inside >= 2:
        print("Two or more points are inside the circular area.")
    else:
        print("Less than two points are inside the circular area.")


