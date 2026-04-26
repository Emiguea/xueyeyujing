from app import app, init_db
import os

if __name__ == '__main__':
    init_db()
    print("=" * 60)
    print("学业预警系统 - 基于决策树")
    print("=" * 60)
    print("")
    print("系统启动中...")
    print("")
    print("访问地址: http://localhost:5000")
    print("")
    print("功能说明:")
    print("  1. 数据概览 - 查看学生统计和风险分布")
    print("  2. 学生管理 - 添加、导入学生数据")
    print("  3. 风险预测 - 对学生进行学业风险评估")
    print("  4. 模型管理 - 训练决策树模型，查看评估指标")
    print("")
    print("=" * 60)
    
    app.run(debug=True, host='0.0.0.0', port=5000)
