//#region node_modules/.nitro/vite/services/ssr/assets/image-data-url-Io8Gyckv.js
/** Shrinks a chosen photo to a small JPEG data URL (max 600px) so it can be saved on the product row. */
async function imageFileToDataUrl(file, max = 600) {
	if (!file.type.startsWith("image/")) throw new Error("Please choose an image file");
	if (file.size > 15728640) throw new Error("Image must be under 15 MB");
	const bmp = await createImageBitmap(file);
	const scale = Math.min(1, max / Math.max(bmp.width, bmp.height));
	const c = document.createElement("canvas");
	c.width = Math.round(bmp.width * scale);
	c.height = Math.round(bmp.height * scale);
	const ctx = c.getContext("2d");
	ctx.fillStyle = "#fff";
	ctx.fillRect(0, 0, c.width, c.height);
	ctx.drawImage(bmp, 0, 0, c.width, c.height);
	bmp.close();
	return c.toDataURL("image/jpeg", .82);
}
//#endregion
export { imageFileToDataUrl as t };
