/** PM2: pm2 start ecosystem.config.cjs */
module.exports = {
  apps: [
    {
      name: "my-anki",
      script: "server.py",
      interpreter: "python3",
      cwd: __dirname,
      env: {
        HOST: "0.0.0.0",
        PORT: "3006",
        SSL: "1",
      },
      autorestart: true,
      max_restarts: 10,
      restart_delay: 3000,
    },
  ],
};
