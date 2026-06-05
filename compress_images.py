#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""图片多级压缩工具 - 支持JPG/PNG/WebP格式的智能压缩与质量验证"""

import os
import sys
import argparse
import io
import numpy as np
from PIL import Image


def analyze_image(image_path):
    """读取图片元数据：格式、尺寸、色彩模式、文件大小等"""
    img = Image.open(image_path)
    file_size = os.path.getsize(image_path)
    fmt = img.format  # JPEG, PNG, WEBP
    width, height = img.size
    mode = img.mode

    # 检测JPG是否已被高度压缩
    highly_compressed = False
    if fmt == "JPEG":
        try:
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=30)
            trial_size = buf.tell()
            # 如果当前文件大小接近或小于quality=30的压缩结果，认为已被高度压缩
            if file_size <= trial_size * 1.1:
                highly_compressed = True
        except Exception:
            pass

    return {
        "path": image_path,
        "format": fmt,
        "width": width,
        "height": height,
        "mode": mode,
        "file_size": file_size,
        "highly_compressed": highly_compressed,
    }


def _format_size(size_bytes):
    """将字节数格式化为可读字符串"""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.2f} MB"


def estimate_compression(image_path, metadata):
    """对每个压缩级别进行内存试压缩，获取精确的预估输出大小"""
    img = Image.open(image_path)
    fmt = metadata["format"]
    estimates = []

    if fmt == "JPEG":
        levels = [
            ("轻度", {"quality": 90}),
            ("中度", {"quality": 80}),
            ("高度", {"quality": 70}),
        ]
        for level_name, params in levels:
            buf = io.BytesIO()
            # JPG不支持RGBA，需转换
            save_img = img.convert("RGB") if img.mode == "RGBA" else img
            save_img.save(buf, format="JPEG", **params)
            est_size = buf.tell()
            estimates.append({
                "level_name": level_name,
                "params": params,
                "estimated_size": est_size,
                "compression_ratio": est_size / metadata["file_size"] if metadata["file_size"] > 0 else 1.0,
            })

    elif fmt == "PNG":
        levels = [
            ("轻度", {"optimize": True}),
            ("中度", {"optimize": True, "quantize_colors": 256}),
            ("高度", {"optimize": True, "quantize_colors": 128}),
        ]
        for level_name, params in levels:
            buf = io.BytesIO()
            save_img = img.copy()
            quantize_colors = params.get("quantize_colors")
            if quantize_colors:
                save_img = save_img.quantize(colors=quantize_colors)
            save_img.save(buf, format="PNG", optimize=params.get("optimize", False))
            est_size = buf.tell()
            estimates.append({
                "level_name": level_name,
                "params": params,
                "estimated_size": est_size,
                "compression_ratio": est_size / metadata["file_size"] if metadata["file_size"] > 0 else 1.0,
            })

    elif fmt == "WEBP":
        levels = [
            ("轻度", {"quality": 90}),
            ("中度", {"quality": 80}),
            ("高度", {"quality": 70}),
        ]
        for level_name, params in levels:
            buf = io.BytesIO()
            img.save(buf, format="WEBP", **params)
            est_size = buf.tell()
            estimates.append({
                "level_name": level_name,
                "params": params,
                "estimated_size": est_size,
                "compression_ratio": est_size / metadata["file_size"] if metadata["file_size"] > 0 else 1.0,
            })

    return estimates


def compress_image(image_path, metadata, output_dir):
    """实际压缩图片并保存到输出目录"""
    img = Image.open(image_path)
    fmt = metadata["format"]
    original_name = os.path.splitext(os.path.basename(image_path))[0]
    ext = os.path.splitext(image_path)[1].lower()
    if ext == ".jpeg":
        ext = ".jpg"
    results = []

    if fmt == "JPEG":
        levels = [
            ("level1", {"quality": 90}),
            ("level2", {"quality": 80}),
            ("level3", {"quality": 70}),
        ]
        for suffix, params in levels:
            out_path = os.path.join(output_dir, f"{original_name}_{suffix}.jpg")
            save_img = img.convert("RGB") if img.mode == "RGBA" else img
            save_img.save(out_path, format="JPEG", **params)
            actual_size = os.path.getsize(out_path)
            results.append({
                "output_path": out_path,
                "actual_size": actual_size,
                "level_name": suffix,
            })

    elif fmt == "PNG":
        levels = [
            ("level1", {"optimize": True}),
            ("level2", {"optimize": True, "quantize_colors": 256}),
            ("level3", {"optimize": True, "quantize_colors": 128}),
        ]
        for suffix, params in levels:
            out_path = os.path.join(output_dir, f"{original_name}_{suffix}.png")
            save_img = img.copy()
            quantize_colors = params.get("quantize_colors")
            if quantize_colors:
                save_img = save_img.quantize(colors=quantize_colors)
            save_img.save(out_path, format="PNG", optimize=params.get("optimize", False))
            actual_size = os.path.getsize(out_path)
            results.append({
                "output_path": out_path,
                "actual_size": actual_size,
                "level_name": suffix,
            })

    elif fmt == "WEBP":
        levels = [
            ("level1", {"quality": 90}),
            ("level2", {"quality": 80}),
            ("level3", {"quality": 70}),
        ]
        for suffix, params in levels:
            out_path = os.path.join(output_dir, f"{original_name}_{suffix}.webp")
            img.save(out_path, format="WEBP", **params)
            actual_size = os.path.getsize(out_path)
            results.append({
                "output_path": out_path,
                "actual_size": actual_size,
                "level_name": suffix,
            })

    return results


def calculate_ssim(image_path1, image_path2):
    """计算两张图片的SSIM（结构相似性指数）"""
    img1 = Image.open(image_path1).convert("L")
    img2 = Image.open(image_path2).convert("L")

    # 确保尺寸一致
    if img1.size != img2.size:
        img2 = img2.resize(img1.size, Image.LANCZOS)

    arr1 = np.array(img1, dtype=np.float64)
    arr2 = np.array(img2, dtype=np.float64)

    # 参数
    C1 = (0.01 * 255) ** 2
    C2 = (0.03 * 255) ** 2
    window_size = 11
    sigma = 1.5

    # 生成高斯窗口
    coords = np.arange(window_size) - window_size // 2
    g = np.exp(-(coords ** 2) / (2 * sigma ** 2))
    g = np.outer(g, g)
    window = g / g.sum()

    # 使用scipy加速卷积，若不可用则回退到FFT卷积
    try:
        from scipy.ndimage import convolve as ndimage_convolve
        def _conv2d(img, kernel):
            return ndimage_convolve(img, kernel, mode='reflect')
    except ImportError:
        from numpy.fft import fft2, ifft2
        def _conv2d(img, kernel):
            kh, kw = kernel.shape
            ph, pw = kh // 2, kw // 2
            padded = np.pad(img, ((ph, ph), (pw, pw)), mode="reflect")
            fh, fw = padded.shape
            fft_kernel = fft2(kernel, s=(fh, fw))
            result = np.real(ifft2(fft2(padded) * fft_kernel))
            return result[ph:ph + img.shape[0], pw:pw + img.shape[1]]

    mu1 = _conv2d(arr1, window)
    mu2 = _conv2d(arr2, window)

    mu1_sq = mu1 ** 2
    mu2_sq = mu2 ** 2
    mu1_mu2 = mu1 * mu2

    sigma1_sq = _conv2d(arr1 ** 2, window) - mu1_sq
    sigma2_sq = _conv2d(arr2 ** 2, window) - mu2_sq
    sigma12 = _conv2d(arr1 * arr2, window) - mu1_mu2

    ssim_map = ((2 * mu1_mu2 + C1) * (2 * sigma12 + C2)) / \
               ((mu1_sq + mu2_sq + C1) * (sigma1_sq + sigma2_sq + C2))

    ssim_value = float(ssim_map.mean())
    return ssim_value


def _print_separator(col_widths):
    """打印表格分隔线"""
    parts = []
    for w in col_widths:
        parts.append("─" * w)
    print("┼".join(parts))


def main():
    parser = argparse.ArgumentParser(description="图片多级压缩工具")
    parser.add_argument("image_paths", nargs="*", help="要压缩的图片路径")
    parser.add_argument("--output-dir", default=None, help="输出目录")
    parser.add_argument("-y", "--yes", action="store_true", help="跳过确认直接压缩")
    args = parser.parse_args()

    # 确定图片列表
    if args.image_paths:
        image_paths = args.image_paths
    else:
        # 扫描当前目录
        supported_exts = {".jpg", ".jpeg", ".png", ".webp"}
        image_paths = []
        for f in os.listdir("."):
            ext = os.path.splitext(f)[1].lower()
            if ext in supported_exts:
                image_paths.append(f)

    if not image_paths:
        print("未找到可处理的图片文件。")
        return

    # 输出目录
    output_dir = args.output_dir
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(image_paths[0]) or ".", "compressed")
    os.makedirs(output_dir, exist_ok=True)

    # ===== 阶段1：分析与估算 =====
    print("=" * 70)
    print("  图片压缩工具 - 分析与估算")
    print("=" * 70)

    all_analysis = []

    for img_path in image_paths:
        print(f"\n📷 正在分析: {img_path}")
        metadata = analyze_image(img_path)
        estimates = estimate_compression(img_path, metadata)

        print(f"  格式: {metadata['format']}  |  尺寸: {metadata['width']}x{metadata['height']}  |  "
              f"色彩模式: {metadata['mode']}  |  文件大小: {_format_size(metadata['file_size'])}")

        if metadata["highly_compressed"]:
            print("  ⚠️  警告: 该图片可能已被高度压缩，进一步压缩可能导致质量严重下降！")

        # 打印估算表格
        col_widths = [8, 14, 14, 14]
        print()
        print(f"  {'级别':^{col_widths[0]}}│{'预估大小':^{col_widths[1]}}│{'压缩比':^{col_widths[2]}}│{'节省空间':^{col_widths[3]}}")
        print("  ", end="")
        _print_separator(col_widths)

        for est in estimates:
            ratio_pct = f"{est['compression_ratio'] * 100:.1f}%"
            saved_pct = f"{(1 - est['compression_ratio']) * 100:.1f}%"
            warn = " ⚠️ 反而变大" if est['compression_ratio'] > 1.0 else ""
            print(f"  {est['level_name']:^{col_widths[0]}}│"
                  f"{_format_size(est['estimated_size']):^{col_widths[1]}}│"
                  f"{ratio_pct:^{col_widths[2]}}│"
                  f"{saved_pct:^{col_widths[3]}}{warn}")

        all_analysis.append({
            "path": img_path,
            "metadata": metadata,
            "estimates": estimates,
        })

    # ===== 确认是否继续 =====
    print()
    if args.yes:
        answer = "y"
    else:
        answer = input("是否继续压缩？(y/n): ").strip().lower()
    if answer not in ("y", "yes", "是"):
        print("已取消压缩。")
        return

    # ===== 阶段2：执行压缩 =====
    print("\n" + "=" * 70)
    print("  图片压缩工具 - 执行压缩")
    print("=" * 70)

    all_results = []

    for item in all_analysis:
        img_path = item["path"]
        metadata = item["metadata"]
        print(f"\n🔄 正在压缩: {img_path}")
        results = compress_image(img_path, metadata, output_dir)
        item["results"] = results
        all_results.append(item)

    # ===== 阶段3：质量验证 =====
    print("\n" + "=" * 70)
    print("  图片压缩工具 - 质量验证 (SSIM)")
    print("=" * 70)

    for item in all_results:
        img_path = item["path"]
        metadata = item["metadata"]
        results = item["results"]
        level_names = ["轻度", "中度", "高度"]

        print(f"\n🔍 验证: {os.path.basename(img_path)}")

        for i, res in enumerate(results):
            ssim_val = calculate_ssim(img_path, res["output_path"])
            res["ssim"] = ssim_val
            res["level_display"] = level_names[i] if i < len(level_names) else f"Level{i+1}"
            warn = ""
            if ssim_val < 0.99:
                warn = " ⚠️ 质量下降明显！"
            print(f"  {res['level_display']}: SSIM = {ssim_val:.4f}{warn}")

    # ===== 最终汇总报告 =====
    print("\n" + "=" * 70)
    print("  图片压缩工具 - 最终汇总报告")
    print("=" * 70)

    for item in all_results:
        img_path = item["path"]
        metadata = item["metadata"]
        results = item["results"]

        print(f"\n📄 {os.path.basename(img_path)}")
        print(f"   原始大小: {_format_size(metadata['file_size'])}  |  "
              f"格式: {metadata['format']}  |  尺寸: {metadata['width']}x{metadata['height']}")

        col_widths = [8, 14, 14, 14, 12]
        print(f"   {'级别':^{col_widths[0]}}│{'实际大小':^{col_widths[1]}}│{'压缩比':^{col_widths[2]}}│{'SSIM':^{col_widths[3]}}│{'输出文件':^{col_widths[4]}}")
        print("   ", end="")
        _print_separator(col_widths)

        for res in results:
            ratio_pct = f"{res['actual_size'] / metadata['file_size'] * 100:.1f}%"
            ssim_str = f"{res['ssim']:.4f}"
            out_name = os.path.basename(res["output_path"])
            print(f"   {res['level_display']:^{col_widths[0]}}│"
                  f"{_format_size(res['actual_size']):^{col_widths[1]}}│"
                  f"{ratio_pct:^{col_widths[2]}}│"
                  f"{ssim_str:^{col_widths[3]}}│"
                  f"{out_name:^{col_widths[4]}}")

    print("\n✅ 压缩完成！输出目录: " + os.path.abspath(output_dir))


if __name__ == "__main__":
    main()
