import cv2
import os

# Get the directory where this script is located
script_dir = os.path.dirname(os.path.abspath(__file__))
# Construct the path to the test image
img_path = os.path.join(script_dir, "..", "test_env", "region_result_non_blur.png")

img = cv2.imread(img_path)
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
retval, threshed = cv2.threshold(gray, 115, 255, cv2.THRESH_BINARY)

cv2.imshow("threshed", threshed)
cv2.imshow("threshed", cv2.resize(threshed, None, fx=2, fy=2))
cv2.waitKey(0)
cv2.destroyAllWindows()