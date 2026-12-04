import numpy as np
import cv2

## Load your image
img = cv2.imread("../media/testFrame.jpg")

## convert image to grayscale and apply a threshold (to the brightness of pixels), show the result.
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
retval, threshed = cv2.threshold(gray, 115, 255, cv2.THRESH_BINARY)

cv2.imshow("threshed", threshed)
cv2.waitKey(0)
cv2.destroyAllWindows()

## Image is quite small, so let's resize (scale-up) by 4 times
cv2.imshow("threshed", cv2.resize(threshed, None, fx=4, fy=4))
cv2.waitKey(0)
cv2.destroyAllWindows()

## if we want to show a resized image multiple times, more efficient to create a function:
def resize_show(win_name, image, scale=4, skip_wait=False):
    cv2.imshow(win_name, cv2.resize(image, None, fx=scale, fy=scale))
    if skip_wait:
        return
    cv2.waitKey(0)
    cv2.destroyAllWindows()

def test_thresh():
    cv2.namedWindow("threshed", cv2.WINDOW_AUTOSIZE)
    def on_change(val):
        retval, threshed = cv2.threshold(gray, val, 255, cv2.THRESH_BINARY)
        resize_show('threshed', threshed, skip_wait=True)

    cv2.createTrackbar('slider', 'threshed', 0, 255, on_change)

    cv2.waitKey(0)
    cv2.destroyAllWindows()

gray_thresh = cv2.multiply(gray, threshed)
blur = cv2.GaussianBlur(gray_thresh, (5, 5), 0)
after_blur = cv2.GaussianBlur(cv2.resize(gray_thresh, None, fx=4, fy=4), (5, 5), 0)

gray_thresh_resized = cv2.resize(gray_thresh, None, fx=4, fy=4)
blur_resized = cv2.resize(blur, None, fx=4, fy=4)

res = np.hstack((gray_thresh_resized, blur_resized, after_blur))
cv2.imshow("res", res)
cv2.waitKey(0)
cv2.destroyAllWindows()