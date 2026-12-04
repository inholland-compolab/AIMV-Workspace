import cv2

img = cv2.imread("test_env/region_result_non_blur.png")
cv2.imshow("test", img)
cv2.waitKey(0)
cv2.destroyAllWindows()