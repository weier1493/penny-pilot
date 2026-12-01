"""AI 配置和模型客户端测试，全部使用 Mock，不访问网络。"""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import patch
from openai import APIError, APIConnectionError, APITimeoutError
from ai.config import AIConfig, ConfigurationError
from ai.llm_client import LLMClient, LLMError


class ConfigTests(unittest.TestCase):
    """验证环境配置读取、缺失项和密钥脱敏。"""

    def load(self, text):
        """在临时目录中写入配置并加载。"""

        with TemporaryDirectory() as folder:
            path = Path(folder) / '.env'
            path.write_text(text, encoding='utf-8')
            return AIConfig.from_env(path)

    def test_config_and_secret_repr(self):
        cfg = self.load('DEEPSEEK_API_KEY=mock-secret\nDEEPSEEK_BASE_URL=https://api.deepseek.com\nDEEPSEEK_MODEL=deepseek-flash')
        self.assertNotIn('mock-secret', repr(cfg))
        self.assertEqual(cfg.model, 'deepseek-flash')

    def test_missing_and_placeholder(self):
        for text in ['', 'DEEPSEEK_API_KEY=your_api_key_here', 'DEEPSEEK_API_KEY=mock-secret']:
            with self.subTest(text=text), self.assertRaises(ConfigurationError):
                self.load(text)

    def test_invalid_url(self):
        with self.assertRaises(ConfigurationError):
            self.load('DEEPSEEK_API_KEY=mock-secret\nDEEPSEEK_BASE_URL=http://example.com\nDEEPSEEK_MODEL=test')

class ClientTests(unittest.TestCase):
    """验证文本、JSON 请求及客户端错误处理。"""

    def setUp(self):
        self.patch = patch('ai.llm_client.OpenAI')
        self.factory = self.patch.start()
        self.addCleanup(self.patch.stop)
        self.sdk = self.factory.return_value
        self.call = self.sdk.chat.completions.create
        self.client = LLMClient(AIConfig(api_key='mock-secret', base_url='https://api.deepseek.com', model='deepseek-flash'))
        self.respond(' OK ')

    def respond(self, content, finish='stop'):
        """设置下一次模型调用的固定响应。"""

        self.call.return_value = NS(choices=[NS(message=NS(content=content), finish_reason=finish)])

    def test_text_and_options(self):
        self.assertEqual(self.client.generate_text('hello'), 'OK')
        self.assertEqual(self.factory.call_args.kwargs['timeout'], 30.0)
        self.assertEqual(self.factory.call_args.kwargs['max_retries'], 0)
        self.assertEqual(self.call.call_args.kwargs['model'], 'deepseek-flash')
        self.assertNotIn('response_format', self.call.call_args.kwargs)

    def test_json(self):
        self.respond('{"amount":25}')
        self.assertEqual(self.client.generate_json('json please'), {'amount':25})
        args=self.call.call_args.kwargs
        self.assertEqual(args['response_format'], {'type':'json_object'})
        self.assertIn('JSON', args['messages'][0]['content'])

    def test_invalid_json(self):
        for content in ['invalid', '[]', '{"x":NaN}', '```json\n{}\n```']:
            self.respond(content)
            with self.subTest(content=content), self.assertRaises(LLMError):
                self.client.generate_json('hello')

    def test_empty_and_incomplete(self):
        for content, finish in [(None,'stop'), ('   ','stop'), ('{}','length'), ('','content_filter')]:
            self.respond(content,finish)
            with self.subTest(content=content,finish=finish), self.assertRaises(LLMError):
                self.client.generate_text('hello')
        self.call.return_value = NS(choices=[])
        with self.assertRaises(LLMError):
            self.client.generate_text('hello')

    def test_errors_are_sanitized(self):
        for error in [APITimeoutError(request=NS(headers={})), APIConnectionError(message='mock-secret',request=NS(headers={})), APIError('mock-secret',request=NS(headers={}),body=None)]:
            self.call.side_effect=error
            with self.subTest(error=type(error)), self.assertRaises(LLMError) as caught:
                self.client.generate_text('hello')
            self.assertNotIn('mock-secret',str(caught.exception))
            self.assertIsNone(caught.exception.__context__)

    def test_bad_prompt_does_not_call_api(self):
        for prompt in ['', ' ', None]:
            with self.assertRaises(ValueError):
                self.client.generate_text(prompt)
        self.call.assert_not_called()

    def test_close(self):
        self.client.close()
        self.sdk.close.assert_called_once()

if __name__ == '__main__':
    unittest.main()
