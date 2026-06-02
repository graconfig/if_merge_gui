"""類似度マトリックス出力モジュール

類似度分析の結果をExcel形式のマトリックスとして出力する。
按模块输出，不同场景放在不同sheet中。
"""

import pandas as pd
from pathlib import Path
from typing import Dict, List, Tuple
from .models import IFInfo


class MatrixExporter:
    """類似度マトリックスのExcelエクスポーター"""
    
    def _calculate_directional_similarity(
        self,
        if1: IFInfo,
        if2: IFInfo,
        use_if1_as_denominator: bool = True
    ) -> float:
        """计算定向相似度（使用指定IF的字段数作为分母）
        
        パラメータ:
            if1: 第一个IF
            if2: 第二个IF
            use_if1_as_denominator: True时使用if1的字段数作为分母，False时使用if2的字段数
            
        返回:
            相似度值（0.0-1.0）
        """
        if not if1.field_pairs or not if2.field_pairs:
            return 0.0
        
        # 计算共同字段对数量
        common_pairs = if1.field_pairs & if2.field_pairs
        common_count = len(common_pairs)
        
        # 根据参数选择分母
        denominator = len(if1.field_pairs) if use_if1_as_denominator else len(if2.field_pairs)
        
        if denominator == 0:
            return 0.0
        
        similarity = common_count / denominator
        return max(0.0, min(1.0, similarity))
    
    def export_similarity_matrix(
        self,
        if_dict: Dict[str, IFInfo],
        similar_pairs: List[Tuple[str, str, float]],
        output_path: str,
        module_name: str = "",
        category_name: str = ""
    ):
        """類似度マトリックスをExcelファイルとして出力（単一シート版、包含最高値和詳細値两个矩阵）
        
        パラメータ:
            if_dict: IF名称からIFInfoへのマッピング
            similar_pairs: (IF1名, IF2名, 類似度)のリスト
            output_path: 出力ファイルパス
            module_name: モジュール名（オプション）
            category_name: 業務内容/分類名（オプション）
        """
        # IF名のリストを取得（ソート済み）
        if_names = sorted(if_dict.keys())
        
        if not if_names:
            print("    警告：IFが見つかりません。マトリックスを生成できません。")
            return
        
        # 類似度辞書を構築（高速検索用）
        similarity_dict = {}
        for if1, if2, sim in similar_pairs:
            similarity_dict[(if1, if2)] = sim
            similarity_dict[(if2, if1)] = sim  # 双方向
        
        # マトリックスデータを構築
        matrix_data = []
        
        # ========== 抬头（只在开始显示一次） ==========
        # ヘッダー行1: モジュール、業務内容
        header_row1 = ["モジュール", "業務内容"] + [""] * (len(if_names) - 1)
        matrix_data.append(header_row1)
        
        # ヘッダー行2: モジュール名、分類名
        header_row2 = [module_name, category_name] + [""] * (len(if_names) - 1)
        matrix_data.append(header_row2)
        
        # 空行
        matrix_data.append([""] * (len(if_names) + 1))
        
        # ========== 第1個矩阵：類似度最高値（上三角，使用min作为分母） ==========
        # 标题行
        title_row1 = ["類似度最高値"] + [""] * len(if_names)
        matrix_data.append(title_row1)
        
        # 列ヘッダー行: 文書管理番号（A列から開始）
        doc_numbers = [if_dict[if_name].doc_number for if_name in if_names]
        column_header = [""] + doc_numbers
        matrix_data.append(column_header)
        
        # データ行: 各IFの類似度（行ヘッダーも文書管理番号）- 上三角
        for i, if1 in enumerate(if_names):
            row = [if_dict[if1].doc_number]  # A列に文書管理番号
            for j, if2 in enumerate(if_names):
                if i == j:
                    # 対角線は "-"
                    row.append("-")
                elif i > j:
                    # 下三角は空
                    row.append("")
                else:
                    # 上三角は類似度値（百分比格式）
                    sim = similarity_dict.get((if1, if2), "")
                    if sim != "":
                        # 转换为百分比格式，保留1位小数
                        percentage = round(sim * 100, 1)
                        row.append(f"{percentage}%")
                    else:
                        row.append("")
            matrix_data.append(row)
        
        # ========== 空行分隔 ==========
        matrix_data.append([""] * (len(if_names) + 1))
        matrix_data.append([""] * (len(if_names) + 1))
        
        # ========== 第2個矩阵：類似度詳細値（完整矩阵，使用行IF作为分母） ==========
        # 标题行
        title_row2 = ["類似度詳細値"] + [""] * len(if_names)
        matrix_data.append(title_row2)
        
        # 空行
        matrix_data.append([""] * (len(if_names) + 1))
        
        # 列ヘッダー行
        column_header2 = [""] + doc_numbers
        matrix_data.append(column_header2)
        
        # データ行 - 完整矩阵（使用行IF作为分母）
        for i, if1_name in enumerate(if_names):
            row = [if_dict[if1_name].doc_number]
            if1 = if_dict[if1_name]
            
            for j, if2_name in enumerate(if_names):
                if i == j:
                    row.append("-")
                else:
                    if2 = if_dict[if2_name]
                    
                    # 计算相似度：始终使用行IF（if1）的字段数作为分母
                    sim = self._calculate_directional_similarity(if1, if2, use_if1_as_denominator=True)
                    
                    if sim > 0:
                        percentage = round(sim * 100, 1)
                        row.append(f"{percentage}%")
                    else:
                        row.append("")
            matrix_data.append(row)
        
        # DataFrameに変換
        df = pd.DataFrame(matrix_data)
        
        # Excelファイルとして保存
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='類似度マトリックス', index=False, header=False)
        
        print(f"    類似度マトリックスを保存しました：{Path(output_path).name}")
    
    def export_module_matrices(
        self,
        module_data: Dict[str, Tuple[str, Dict[str, IFInfo], List[Tuple[str, str, float]]]],
        output_path: str,
        module_name: str
    ):
        """按模块输出多sheet相似度矩阵
        
        パラメータ:
            module_data: {scenario: (category_name, if_dict, similar_pairs)}
            output_path: 输出文件路径
            module_name: 模块名（如FI、SD）
        """
        if not module_data:
            print(f"    警告：モジュール {module_name} のデータが見つかりません。")
            return
        
        # 创建Excel writer
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            for scenario, (category_name, if_dict, similar_pairs) in module_data.items():
                # Sheet名：モジュール_業務内容_類似度（特殊文字を除去）
                safe_module = module_name.replace('/', '_').replace('\\', '_').replace(':', '_').replace('*', '_').replace('?', '_').replace('[', '_').replace(']', '_')
                sheet_name = f"{safe_module}_{scenario}_類似度"
                # Excel sheet名最大31字符
                if len(sheet_name) > 31:
                    sheet_name = sheet_name[:31]
                
                # 生成矩阵数据
                matrix_df = self._build_matrix_dataframe(
                    if_dict, 
                    similar_pairs, 
                    module_name, 
                    scenario
                )
                
                # 写入sheet
                matrix_df.to_excel(writer, sheet_name=sheet_name, index=False, header=False)
        
        print(f"    類似度マトリックス（モジュール別）を保存しました：{Path(output_path).name}")
    
    def _build_matrix_dataframe(
        self,
        if_dict: Dict[str, IFInfo],
        similar_pairs: List[Tuple[str, str, float]],
        module_name: str,
        scenario: str
    ) -> pd.DataFrame:
        """构建矩阵DataFrame（包含最高値和詳細値两个矩阵）
        
        パラメータ:
            if_dict: IF信息字典
            similar_pairs: 相似度对列表（使用min作为分母）
            module_name: 模块名
            scenario: 业务场景名
            
        返回:
            矩阵DataFrame（包含两个矩阵：最高値和詳細値）
        """
        # IF名のリストを取得（ソート済み）
        if_names = sorted(if_dict.keys())
        
        if not if_names:
            return pd.DataFrame()
        
        # 類似度辞書を構築（使用min作为分母的相似度）
        similarity_dict = {}
        for if1, if2, sim in similar_pairs:
            similarity_dict[(if1, if2)] = sim
            similarity_dict[(if2, if1)] = sim
        
        # マトリックスデータを構築
        matrix_data = []
        
        # ========== 抬头（只在开始显示一次） ==========
        # ヘッダー行1: モジュール、業務内容
        header_row1 = ["モジュール", "業務内容"] + [""] * (len(if_names) - 1)
        matrix_data.append(header_row1)
        
        # ヘッダー行2: モジュール名、場景名
        header_row2 = [module_name, scenario] + [""] * (len(if_names) - 1)
        matrix_data.append(header_row2)
        
        # 空行
        matrix_data.append([""] * (len(if_names) + 1))
        
        # ========== 第1個矩阵：類似度最高値（上三角，使用min作为分母） ==========
        # 标题行
        title_row1 = ["類似度最高値"] + [""] * len(if_names)
        matrix_data.append(title_row1)
        
        # 列ヘッダー: 文書管理番号
        doc_numbers = [if_dict[if_name].doc_number for if_name in if_names]
        column_header = [""] + doc_numbers
        matrix_data.append(column_header)
        
        # データ行（上三角のみ）
        for i, if1 in enumerate(if_names):
            row = [if_dict[if1].doc_number]
            for j, if2 in enumerate(if_names):
                if i == j:
                    row.append("-")
                elif i > j:
                    # 下三角为空
                    row.append("")
                else:
                    # 上三角显示相似度（使用min作为分母）
                    sim = similarity_dict.get((if1, if2), "")
                    if sim != "":
                        percentage = round(sim * 100, 1)
                        row.append(f"{percentage}%")
                    else:
                        row.append("")
            matrix_data.append(row)
        
        # ========== 空行分隔 ==========
        matrix_data.append([""] * (len(if_names) + 1))
        matrix_data.append([""] * (len(if_names) + 1))
        
        # ========== 第2個矩阵：類似度詳細値（完整矩阵，使用行IF作为分母） ==========
        # 标题行
        title_row2 = ["類似度詳細値"] + [""] * len(if_names)
        matrix_data.append(title_row2)
        
        # 空行（在标题和列头之间）
        matrix_data.append([""] * (len(if_names) + 1))
        
        # 列ヘッダー: 文書管理番号
        column_header2 = [""] + doc_numbers
        matrix_data.append(column_header2)
        
        # データ行（完整矩阵，使用行IF作为分母）
        for i, if1_name in enumerate(if_names):
            row = [if_dict[if1_name].doc_number]
            if1 = if_dict[if1_name]
            
            for j, if2_name in enumerate(if_names):
                if i == j:
                    row.append("-")
                else:
                    if2 = if_dict[if2_name]
                    
                    # 计算相似度：始终使用行IF（if1）的字段数作为分母
                    sim = self._calculate_directional_similarity(if1, if2, use_if1_as_denominator=True)
                    
                    if sim > 0:
                        percentage = round(sim * 100, 1)
                        row.append(f"{percentage}%")
                    else:
                        row.append("")
            matrix_data.append(row)
        
        return pd.DataFrame(matrix_data)
    




# =====================================================================
# JSON 驱动入口（GUI 端使用，从 CAP MergeResult 直接消费）
# =====================================================================

import logging
import re

_logger = logging.getLogger('ifmerge_gui.core.matrix_writer')


def _sanitize(name: str) -> str:
    """Excel sheet 名 / 文件夹名安全化。Excel sheet 名上限 31 字。"""
    if not name:
        return "_"
    return re.sub(r'[\\/:*?\[\]]', '_', name)


def _pct(v: float) -> str:
    """0.85 → '85.0%'。0/None → '' 不显示。"""
    if v is None:
        return ''
    try:
        f = float(v)
    except (TypeError, ValueError):
        return ''
    if f <= 0:
        return ''
    return f"{round(f * 100, 1)}%"


def _build_dataframe_from_scenario(scenario_obj: dict,
                                   module_name: str) -> pd.DataFrame:
    """从单个 scenarioMatrix JSON 构建 DataFrame（两个矩阵并排）。

    与原 Python matrix_exporter._build_matrix_dataframe 输出格式一致。
    """
    scenario = scenario_obj.get('scenario', '')
    axis = scenario_obj.get('axis', {}) or {}
    if_names: list = axis.get('ifNames', []) or []
    doc_numbers: list = axis.get('documentNumbers', []) or []
    max_sim: list = scenario_obj.get('maxSimilarity', []) or []
    dir_sim: list = scenario_obj.get('directionalSimilarity', []) or []

    n = len(if_names)
    matrix_data: list[list] = []

    # 抬头
    matrix_data.append(["モジュール", "業務内容"] + [""] * max(0, n - 1))
    matrix_data.append([module_name, scenario] + [""] * max(0, n - 1))
    matrix_data.append([""] * (n + 1))

    # === 第 1 个矩阵：類似度最高値（上三角） ===
    matrix_data.append(["類似度最高値"] + [""] * n)
    matrix_data.append([""] + list(doc_numbers))
    for i in range(n):
        row = [doc_numbers[i]]
        for j in range(n):
            if i == j:
                row.append("-")
            elif i > j:
                row.append("")
            else:
                v = max_sim[i][j] if i < len(max_sim) and j < len(max_sim[i]) else None
                row.append(_pct(v))
        matrix_data.append(row)

    # 空行
    matrix_data.append([""] * (n + 1))
    matrix_data.append([""] * (n + 1))

    # === 第 2 个矩阵：類似度詳細値（完整矩阵，方向：行 IF 作分母） ===
    matrix_data.append(["類似度詳細値"] + [""] * n)
    matrix_data.append([""] * (n + 1))
    matrix_data.append([""] + list(doc_numbers))
    for i in range(n):
        row = [doc_numbers[i]]
        for j in range(n):
            if i == j:
                row.append("-")
            else:
                v = None
                if i < len(dir_sim) and j < len(dir_sim[i]):
                    cell = dir_sim[i][j]
                    if isinstance(cell, dict):
                        v = cell.get('rowToCol')
                    elif isinstance(cell, (int, float)):
                        v = cell
                row.append(_pct(v))
        matrix_data.append(row)

    return pd.DataFrame(matrix_data)


def write_matrices_from_json(matrices: list,
                             output_dir: str | Path,
                             ) -> list[Path]:
    """从 CAP MergeResult.similarityMatrices JSON 写出多个 Excel。

    每个 module 一个 Excel 文件，每个 scenario 一个 sheet。

    Args:
        matrices: similarityMatrices JSON 数组
        output_dir: 输出根目录（每 module 在子目录里）

    Returns:
        生成的 Excel 文件路径列表
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    for mod in matrices or []:
        module = mod.get('module', '') or 'unknown'
        safe_mod = _sanitize(module)
        mod_dir = output_path / safe_mod
        mod_dir.mkdir(parents=True, exist_ok=True)
        file_path = mod_dir / f"類似度マトリックス_{safe_mod}.xlsx"

        scenarios = mod.get('scenarios', []) or []
        if not scenarios:
            _logger.warning("Module %s 无 scenario，跳过", module)
            continue

        with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
            for s in scenarios:
                scenario = s.get('scenario', '') or '_'
                sheet_name = f"{safe_mod}_{_sanitize(scenario)}_類似度"
                if len(sheet_name) > 31:
                    sheet_name = sheet_name[:31]

                df = _build_dataframe_from_scenario(s, module)
                df.to_excel(writer, sheet_name=sheet_name,
                            index=False, header=False)

        _logger.info("類似度マトリックス 写入: %s", file_path)
        written.append(file_path)

    return written
