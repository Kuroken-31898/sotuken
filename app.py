from flask import Flask, render_template, request, jsonify, send_file
import cv2
import numpy as np
import os
import json
from datetime import datetime
import base64

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['OUTPUT_FOLDER'] = 'outputs'

# フォルダを作成
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)

class CellTracker:
    def __init__(self):
        self.video_path = None
        self.cap = None
        self.total_frames = 0
        self.current_frame = 0
        self.processing_params = {
            'processing_method': 'threshold',  # 'threshold' or 'laplacian_gaussian'
            'blur_kernel': 5,
            'threshold_value': 127,
            'laplacian_kernel': 3,
            'gaussian_kernel': 5,
            'laplacian_threshold': 50,
            'min_area': 100,
            'max_area': 5000,
            'max_aspect_ratio': 3.0,
            'morphology_kernel': 5,
            'morphology_iterations': 2
        }
        self.cell_tracks = []
        self.next_cell_id = 1
        
    def load_video(self, video_path):
        self.video_path = video_path
        self.cap = cv2.VideoCapture(video_path)
        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        return True
    
    def get_frame(self, frame_num):
        if self.cap is None:
            return None
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
        ret, frame = self.cap.read()
        if ret:
            return frame
        return None
    
    def process_frame(self, frame, params=None):
        if params is None:
            params = self.processing_params
            
        # グレースケール変換
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        if params['processing_method'] == 'threshold':
            # 従来の閾値処理
            blurred = cv2.GaussianBlur(gray, (params['blur_kernel'], params['blur_kernel']), 0)
            _, binary = cv2.threshold(blurred, params['threshold_value'], 255, cv2.THRESH_BINARY)
        else:
            # ラプラシアン・ガウシアンフィルター処理
            binary = self.apply_laplacian_gaussian_filter(gray, params)
        
        # モルフォロジー処理
        kernel = np.ones((params['morphology_kernel'], params['morphology_kernel']), np.uint8)
        processed = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, 
                                   iterations=params['morphology_iterations'])
        processed = cv2.morphologyEx(processed, cv2.MORPH_OPEN, kernel, 
                                   iterations=params['morphology_iterations'])
        
        return processed
    
    def apply_laplacian_gaussian_filter(self, gray, params):
        """ラプラシアン・ガウシアンフィルターの適用"""
        # ガウシアンフィルターでノイズ除去
        gaussian = cv2.GaussianBlur(gray, (params['gaussian_kernel'], params['gaussian_kernel']), 0)
        
        # ラプラシアンフィルターでエッジ検出
        laplacian = cv2.Laplacian(gaussian, cv2.CV_64F, ksize=params['laplacian_kernel'])
        
        # 絶対値を取る（正負両方のエッジを検出）
        laplacian_abs = np.absolute(laplacian)
        
        # 8ビット形式に変換
        laplacian_8u = np.uint8(laplacian_abs)
        
        # 閾値処理
        _, binary = cv2.threshold(laplacian_8u, params['laplacian_threshold'], 255, cv2.THRESH_BINARY)
        
        return binary
    
    def calculate_aspect_ratio(self, contour):
        """輪郭のアスペクト比を計算"""
        rect = cv2.minAreaRect(contour)
        width, height = rect[1]
        if height == 0:
            return float('inf')
        aspect_ratio = max(width, height) / min(width, height)
        return aspect_ratio
    
    def detect_cells(self, binary_frame, params=None):
        if params is None:
            params = self.processing_params
            
        # 輪郭検出
        contours, _ = cv2.findContours(binary_frame, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        cells = []
        for contour in contours:
            area = cv2.contourArea(contour)
            aspect_ratio = self.calculate_aspect_ratio(contour)
            
            # 面積とアスペクト比でフィルタリング
            if (params['min_area'] <= area <= params['max_area'] and 
                aspect_ratio <= params['max_aspect_ratio']):
                
                # 重心計算
                M = cv2.moments(contour)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    cells.append({
                        'contour': contour.tolist(),
                        'center': (cx, cy),
                        'area': area,
                        'aspect_ratio': aspect_ratio
                    })
        
        return cells
    
    def track_cells(self, new_cells, max_distance=50):
        if not self.cell_tracks:
            # 初回フレーム：新しいトラックを作成
            for cell in new_cells:
                self.cell_tracks.append({
                    'id': self.next_cell_id,
                    'positions': [cell['center']],
                    'areas': [cell['area']],
                    'aspect_ratios': [cell['aspect_ratio']],
                    'active': True
                })
                self.next_cell_id += 1
        else:
            # 既存のトラックと新しい細胞をマッチング
            used_cells = []
            for track in self.cell_tracks:
                if not track['active']:
                    continue
                    
                last_pos = track['positions'][-1]
                best_match = None
                best_distance = float('inf')
                
                for i, cell in enumerate(new_cells):
                    if i in used_cells:
                        continue
                    
                    distance = np.sqrt((cell['center'][0] - last_pos[0])**2 + 
                                     (cell['center'][1] - last_pos[1])**2)
                    
                    if distance < max_distance and distance < best_distance:
                        best_match = i
                        best_distance = distance
                
                if best_match is not None:
                    track['positions'].append(new_cells[best_match]['center'])
                    track['areas'].append(new_cells[best_match]['area'])
                    track['aspect_ratios'].append(new_cells[best_match]['aspect_ratio'])
                    used_cells.append(best_match)
                else:
                    # トラック終了
                    track['active'] = False
            
            # 新しい細胞のトラックを作成
            for i, cell in enumerate(new_cells):
                if i not in used_cells:
                    self.cell_tracks.append({
                        'id': self.next_cell_id,
                        'positions': [cell['center']],
                        'areas': [cell['area']],
                        'aspect_ratios': [cell['aspect_ratio']],
                        'active': True
                    })
                    self.next_cell_id += 1

    def create_overlay_frame(self, original_frame, cells, frame_num):
        overlay = original_frame.copy()
        
        # 面積のサイズ感を示すオーバーレイを描画
        self.draw_area_guides(overlay)
        
        # 細胞の輪郭を描画
        colors = [(0, 255, 0), (255, 0, 0), (0, 0, 255), (255, 255, 0), 
                 (255, 0, 255), (0, 255, 255)]
        
        for i, cell in enumerate(cells):
            contour = np.array(cell['contour'], dtype=np.int32)
            color = colors[i % len(colors)]
            cv2.drawContours(overlay, [contour], -1, color, 2)
            
            # 中心点
            cv2.circle(overlay, cell['center'], 3, color, -1)
            
            # 面積とアスペクト比表示
            cv2.putText(overlay, f"Area: {int(cell['area'])}", 
                       (cell['center'][0] + 10, cell['center'][1]), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
            cv2.putText(overlay, f"AR: {cell['aspect_ratio']:.2f}", 
                       (cell['center'][0] + 10, cell['center'][1] + 15), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
        
        # トラック履歴を描画
        for track in self.cell_tracks:
            if len(track['positions']) > 1:
                color = colors[track['id'] % len(colors)]
                positions = track['positions'][:frame_num + 1]
                for i in range(1, len(positions)):
                    cv2.line(overlay, positions[i-1], positions[i], color, 2)
        
        return overlay
    
    def draw_area_guides(self, frame):
        h, w = frame.shape[:2]
        
        # 最小面積の円を左上に描画
        min_radius = int(np.sqrt(self.processing_params['min_area'] / np.pi))
        cv2.circle(frame, (30 + min_radius, 30 + min_radius), min_radius, (100, 100, 100), 2)
        cv2.putText(frame, f"Min: {self.processing_params['min_area']}", 
                   (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 100), 1)
        
        # 最大面積の円を右上に描画
        max_radius = int(np.sqrt(self.processing_params['max_area'] / np.pi))
        if max_radius < w // 4:  # 画面に収まる場合のみ
            cv2.circle(frame, (w - 30 - max_radius, 30 + max_radius), max_radius, (150, 150, 150), 2)
            cv2.putText(frame, f"Max: {self.processing_params['max_area']}", 
                       (w - 120, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150, 150, 150), 1)

    def draw_area_guides_center(self, frame):
        """画像中央に面積ガイドとアスペクト比ガイドを描画"""
        h, w = frame.shape[:2]
        center_x, center_y = w // 2, h // 2
        
        # 最小面積の円（青色）
        min_radius = int(np.sqrt(self.processing_params['min_area'] / np.pi))
        cv2.circle(frame, (center_x, center_y), min_radius, (255, 0, 0), 2)  # 青色
        cv2.putText(frame, f"Min: {self.processing_params['min_area']}", 
                   (center_x - 60, center_y - min_radius - 10), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
        
        # 最大面積の円（赤色）
        max_radius = int(np.sqrt(self.processing_params['max_area'] / np.pi))
        # 画面に収まるかチェック
        if max_radius < min(w, h) // 3:
            cv2.circle(frame, (center_x, center_y), max_radius, (0, 0, 255), 2)  # 赤色
            cv2.putText(frame, f"Max: {self.processing_params['max_area']}", 
                       (center_x - 60, center_y + max_radius + 25), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        else:
            # 大きすぎる場合は角に表示
            cv2.putText(frame, f"Max: {self.processing_params['max_area']} (Too large)", 
                       (10, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        
        # アスペクト比ガイドの長方形（緑色）
        self.draw_aspect_ratio_guide(frame, center_x, center_y + max_radius + 80)
    
    def draw_aspect_ratio_guide(self, frame, center_x, center_y):
        """アスペクト比ガイドの長方形を描画"""
        max_aspect_ratio = self.processing_params['max_aspect_ratio']
        long_side = 20000  # 長い辺の長さ（ピクセル）
        
        # 短い辺の長さを計算
        short_side = int(long_side / max_aspect_ratio)
        
        # 描画サイズを画面に合わせて調整
        h, w = frame.shape[:2]
        scale_factor = min(w * 0.3 / long_side, h * 0.2 / short_side, 1.0)
        
        display_long = int(long_side * scale_factor)
        display_short = int(short_side * scale_factor)
        
        # 長方形の描画
        rect_x1 = center_x - display_long // 2
        rect_y1 = center_y - display_short // 2
        rect_x2 = center_x + display_long // 2
        rect_y2 = center_y + display_short // 2
        
        # 画面内に収まるように調整
        if rect_x1 >= 10 and rect_x2 < w - 10 and rect_y1 >= 10 and rect_y2 < h - 10:
            cv2.rectangle(frame, (rect_x1, rect_y1), (rect_x2, rect_y2), (0, 255, 0), 2)  # 緑色
            cv2.putText(frame, f"Max AR: {max_aspect_ratio:.1f}", 
                       (center_x - 60, center_y - display_short // 2 - 10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.putText(frame, f"({long_side}x{short_side}px)", 
                       (center_x - 60, center_y + display_short // 2 + 25), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
        else:
            # 画面に収まらない場合は左下に情報表示
            cv2.putText(frame, f"Max AR: {max_aspect_ratio:.1f} ({long_side}x{short_side}px)", 
                       (10, h - 40), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

    def export_video(self, output_path):
        if self.cap is None:
            return False
        
        # 動画の設定取得
        fps = self.cap.get(cv2.CAP_PROP_FPS)
        width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        # 出力動画の設定
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        # 全フレーム処理
        self.cell_tracks = []  # トラックをリセット
        self.next_cell_id = 1
        
        for frame_num in range(self.total_frames):
            frame = self.get_frame(frame_num)
            if frame is None:
                break
            
            # フレーム処理
            binary = self.process_frame(frame)
            cells = self.detect_cells(binary)
            self.track_cells(cells)
            
            # オーバーレイ作成
            overlay_frame = self.create_overlay_frame(frame, cells, frame_num)
            out.write(overlay_frame)
        
        out.release()
        return True

tracker = CellTracker()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_video():
    if 'video' not in request.files:
        return jsonify({'error': 'No video file'})
    
    file = request.files['video']
    if file.filename == '':
        return jsonify({'error': 'No video selected'})
    
    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    
    if tracker.load_video(filepath):
        return jsonify({
            'success': True,
            'total_frames': tracker.total_frames,
            'filename': filename
        })
    else:
        return jsonify({'error': 'Failed to load video'})

@app.route('/get_frame/<int:frame_num>')
def get_frame(frame_num):
    frame = tracker.get_frame(frame_num)
    if frame is None:
        return jsonify({'error': 'Frame not found'})
    
    # フレームをbase64エンコード
    _, buffer = cv2.imencode('.jpg', frame)
    frame_base64 = base64.b64encode(buffer).decode('utf-8')
    
    return jsonify({
        'frame': frame_base64,
        'width': frame.shape[1],
        'height': frame.shape[0]
    })

@app.route('/preview_frame', methods=['POST'])
def preview_frame():
    """パラメータ変更時のリアルタイムプレビュー"""
    data = request.json
    frame_num = data.get('frame_num', 0)
    params = data.get('params', {})
    
    # 一時的にパラメータを設定（保存はしない）
    temp_params = tracker.processing_params.copy()
    temp_params.update(params)
    
    frame = tracker.get_frame(frame_num)
    if frame is None:
        return jsonify({'error': 'Frame not found'})
    
    # 元画像に面積ガイドとアスペクト比ガイドを追加
    original_with_guide = frame.copy()
    # 一時的にパラメータを更新してガイドを描画
    original_processing_params = tracker.processing_params.copy()
    tracker.processing_params.update(params)
    tracker.draw_area_guides_center(original_with_guide)
    tracker.processing_params = original_processing_params  # 元に戻す
    
    # 二値化処理
    binary = tracker.process_frame(frame, temp_params)
    
    # 画像をbase64エンコード
    _, buffer = cv2.imencode('.jpg', original_with_guide)
    original_base64 = base64.b64encode(buffer).decode('utf-8')
    
    _, buffer = cv2.imencode('.jpg', binary)
    binary_base64 = base64.b64encode(buffer).decode('utf-8')
    
    return jsonify({
        'original_frame': original_base64,
        'binary_frame': binary_base64
    })

@app.route('/process_frame', methods=['POST'])
def process_frame():
    data = request.json
    frame_num = data.get('frame_num', 0)
    params = data.get('params', {})
    
    # パラメータ更新
    tracker.processing_params.update(params)
    
    frame = tracker.get_frame(frame_num)
    if frame is None:
        return jsonify({'error': 'Frame not found'})
    
    # フレーム処理
    binary = tracker.process_frame(frame)
    cells = tracker.detect_cells(binary)
    
    # 結果画像作成
    overlay = tracker.create_overlay_frame(frame, cells, frame_num)
    
    # 画像をbase64エンコード
    _, buffer = cv2.imencode('.jpg', binary)
    binary_base64 = base64.b64encode(buffer).decode('utf-8')
    
    _, buffer = cv2.imencode('.jpg', overlay)
    overlay_base64 = base64.b64encode(buffer).decode('utf-8')
    
    return jsonify({
        'binary_frame': binary_base64,
        'overlay_frame': overlay_base64,
        'cell_count': len(cells),
        'cells': cells
    })

@app.route('/export_video', methods=['POST'])
def export_video():
    output_filename = f"tracked_cells_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
    output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)
    
    if tracker.export_video(output_path):
        return jsonify({
            'success': True,
            'filename': output_filename
        })
    else:
        return jsonify({'error': 'Export failed'})

@app.route('/download/<filename>')
def download_file(filename):
    filepath = os.path.join(app.config['OUTPUT_FOLDER'], filename)
    if os.path.exists(filepath):
        return send_file(filepath, as_attachment=True)
    else:
        return jsonify({'error': 'File not found'})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
