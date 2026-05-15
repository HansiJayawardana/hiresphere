/** Generated for Amplify Hosting — set via Amplify Console env vars or .env */
const poolId = import.meta.env.VITE_COGNITO_USER_POOL_ID || "";
const clientId = import.meta.env.VITE_COGNITO_CLIENT_ID || "";
const region = import.meta.env.VITE_COGNITO_REGION || "eu-west-1";

const amplifyConfig = {
  Auth: {
    Cognito: {
      userPoolId: poolId,
      userPoolClientId: clientId,
      loginWith: { email: true },
    },
  },
};

export default amplifyConfig;
export const cognitoConfigured = Boolean(poolId && clientId);
