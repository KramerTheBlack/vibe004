from flask import Flask, request, send_file, jsonify
import os
import yaml
import re
from datetime import datetime
from pathlib import Path

app = Flask(__name__)

def parse_instructions(text):
    """Parse instruction text and extract configuration parameters."""
    
    result = {
        'updtag': '',
        'alfport': '8081',
        'shareport': '8080',
        'weblogin': 'admin',
        'depsm': 'NO',
        'depform': 'NO',
        'depgo': 'NO',
        'deprep': 'NO',
        'rarm': 'NO',
        'arms': '',
        'deployForms': [],
        'removeArms': [],
        'removeReports': [],
        'removeGroupActions': [],
        'deploySM': [],
        'deployGroupActions': [],
        'deployReports': [],
        'workflows': []
    }
    
    # Extract UPDTAG (version) - looks like "4.8.3_2025.12.30"
    updtag_match = re.search(r'(\d+\.\d+\.\d+_\d{4}\.\d{2}\.\d{2})', text)
    if updtag_match:
        result['updtag'] = updtag_match.group(1)
    
    # Check for deployment sections in instructions
    if 'Развернуть АРМы' in text or 'удалить АРМы' in text.lower():
        result['rarm'] = 'YES'
        
    if 'Развернуть все формы' in text:
        result['depform'] = 'YES'
        result['deployForms'] = ['all']
        
    if 'Развернуть все МС' in text or 'Машины состояний' in text:
        result['depsm'] = 'YES'
        
    if 'Развернуть все ГО' in text:
        result['depgo'] = 'YES'
        
    if 'Развернуть все отчеты' in text:
        result['deprep'] = 'YES'
    
    # Extract specific tasks (RNTP, ROSECMALF numbers)
    tasks = re.findall(r'(RNTP-\d+|ROSECMALF-\d+)', text)
    result['tasks'] = tasks
    
    # Extract ARM names to deploy
    arm_pattern = r'Развернуть АРМы\s*\n\s*(.+?)(?:\n\s*-|$)'
    arm_match = re.search(arm_pattern, text, re.DOTALL)
    if arm_match:
        arms_text = arm_match.group(1)
        arms = [a.strip() for a in arms_text.split('\n') if a.strip() and not a.strip().startswith('#')]
        result['arms_list'] = arms
    
    return result

def generate_yml(config):
    """Generate lecmpatcher.yml content."""
    
    yml_content = {
        'deployForms': config.get('deployForms', [])
    }
    
    return yaml.dump(yml_content, allow_unicode=True, sort_keys=False, default_flow_style=False)

def generate_env(config):
    """Generate release.env content."""
    
    env_lines = [
        f"# Порт альфрески",
        f"ALFPORT={config.get('alfport', '8081')}",
        f"# Порт шары",
        f"SHAREPORT={config.get('shareport', '8080')}",
        f"# Логин для входа в веб",
        f"WEBLOGIN={config.get('weblogin', 'admin')}",
        "",
        "## Параметры обновления ##",
        f"# Указываем версию обновления",
        f"UPDTAG={config.get('updtag', 'unknown')}",
        f"# Разворачивания",
        f"# Машины состояний",
        f"DEPSM={config.get('depsm', 'NO')}",
        f"# Формы",
        f"DEPFRM={config.get('depform', 'NO')}",
        f"# ГО",
        f"DEPGO={config.get('depgo', 'NO')}",
        f"# Отчёты",
        f"DEPREP={config.get('deprep', 'NO')}",
        f"# АРМы. Перед обновлением удаляются, после обновления - разворачиваются",
        f"RARM={config.get('rarm', 'NO')}",
    ]
    
    arms = config.get('arms_list', [])
    if arms:
        env_lines.append(f"# Список АРМов для переразвёртывания")
        env_lines.append('ARMS="' + '\\n'.join(arms) + '"')
    
    return '\n'.join(env_lines)

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        try:
            text = request.form.get('instructions', '')
            if not text:
                return jsonify({'error': 'No instructions provided'}), 400
            
            config = parse_instructions(text)
            
            # Create output directory based on UPDTAG
            updtag = config.get('updtag', 'unknown')
            output_dir = Path('/app/output') / updtag
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Generate files
            yml_path = output_dir / f'{updtag}.yml'
            env_path = output_dir / 'release.env'
            
            with open(yml_path, 'w', encoding='utf-8') as f:
                f.write(generate_yml(config))
            
            with open(env_path, 'w', encoding='utf-8') as f:
                f.write(generate_env(config))
            
            return jsonify({
                'success': True,
                'updtag': updtag,
                'files_created': [str(yml_path), str(env_path)],
                'config': config
            })
            
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    return '''
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>LECM Release Config Generator</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 50px auto; padding: 20px; }
        textarea { width: 100%; height: 300px; margin: 10px 0; padding: 10px; }
        button { background: #007bff; color: white; border: none; padding: 15px 30px; cursor: pointer; font-size: 16px; }
        button:hover { background: #0056b3; }
        .result { margin-top: 20px; padding: 15px; background: #f8f9fa; border-radius: 5px; }
        pre { background: #272822; color: #f8f8f2; padding: 15px; border-radius: 5px; overflow-x: auto; }
        .success { color: #28a745; }
        .error { color: #dc3545; }
    </style>
</head>
<body>
    <h1>Генератор конфигурации обновления LECM</h1>
    <form method="POST">
        <label>Вставьте текст инструкции:</label>
        <textarea name="instructions" placeholder="Вставьте сюда текст инструкции по обновлению..."></textarea>
        <button type="submit">Сгенерировать конфигурацию</button>
    </form>
    <div id="result"></div>
    <script>
        document.querySelector('form').onsubmit = async function(e) {
            e.preventDefault();
            const formData = new FormData(this);
            const resultDiv = document.getElementById('result');
            resultDiv.innerHTML = '<p>Обработка...</p>';
            
            try {
                const response = await fetch('/', {
                    method: 'POST',
                    body: formData
                });
                const data = await response.json();
                
                if (data.error) {
                    resultDiv.innerHTML = '<p class="error">Ошибка: ' + data.error + '</p>';
                } else {
                    resultDiv.innerHTML = '<div class="result success"><h3>Успешно!</h3>' +
                        '<p>Создана папка: ' + data.updtag + '</p>' +
                        '<p>Файлы:</p>' +
                        '<ul>' + data.files_created.map(f => '<li>' + f + '</li>').join('') + '</ul>' +
                        '</div>' +
                        '<h4>release.env:</h4>' +
                        '<pre>' + data.config.arms_list.join('\\n') + '</pre>';
                }
            } catch (err) {
                resultDiv.innerHTML = '<p class="error">Ошибка: ' + err.message + '</p>';
            }
        };
    </script>
</body>
</html>
    '''

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
