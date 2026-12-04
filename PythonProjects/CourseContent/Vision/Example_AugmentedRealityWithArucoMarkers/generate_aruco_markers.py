import cv2 as cv
import numpy as np

# Example in old/deprecated OpenCV function names. Rewrite the functions to their updated version.
# currently only 1 marker is generated. The video shows 4 markers. Generate also the other 3.

# Load the predefined dictionary
dictionary = cv.aruco.Dictionary_create(cv.aruco.DICT_6X6_250)

# Generate the marker
markerImage = np.zeros((200, 200), dtype=np.uint8)
markerImage = cv.aruco.drawMarker(dictionary, 33, 200, markerImage, 1)

cv.imwrite("marker33.png", markerImage)
