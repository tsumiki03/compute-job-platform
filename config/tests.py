from django.test import SimpleTestCase


class HomePageTests(SimpleTestCase):
    def test_home_shows_development_status(self):
        response = self.client.get("/")
        self.assertTemplateUsed(response, "home.html")
        self.assertContains(response, "計算ジョブ実行基盤")
        self.assertContains(response, "開発用Webサーバーが起動しています。")
