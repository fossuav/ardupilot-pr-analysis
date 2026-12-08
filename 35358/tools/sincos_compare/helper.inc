static void calculate_sinf_cosf(float angle_rad, float &sin_angle, float &cos_angle)
{
    static constexpr float QUARTER_PI_RAD = 0.785398163f;
    static constexpr float THREE_QUARTER_PI_RAD = 2.35619449f;
    // pi/2 and pi as their nearest float and the remainder to the exact value
    static constexpr float HALF_PI_HIGH_RAD = 1.57079637f;
    static constexpr float HALF_PI_LOW_RAD = -4.37113900e-08f;
    static constexpr float PI_HIGH_RAD = 3.14159274f;
    static constexpr float PI_LOW_RAD = -8.74227801e-08f;
    // Cephes sinf.c, sincof[] and coscof[]
    static constexpr float SIN_X3 = -1.6666654611e-1f;
    static constexpr float SIN_X5 = 8.3321608736e-3f;
    static constexpr float SIN_X7 = -1.9515295891e-4f;
    static constexpr float COS_X4 = 4.166664568298827e-2f;
    static constexpr float COS_X6 = -1.388731625493765e-3f;
    static constexpr float COS_X8 = 2.443315711809948e-5f;

    const bool upper_quarter = angle_rad >= THREE_QUARTER_PI_RAD;
    const bool middle_half = !upper_quarter && angle_rad > QUARTER_PI_RAD;

    float x_rad = angle_rad;
    if (middle_half) {
        x_rad = (angle_rad - HALF_PI_HIGH_RAD) - HALF_PI_LOW_RAD;
    } else if (upper_quarter) {
        x_rad = (PI_HIGH_RAD - angle_rad) + PI_LOW_RAD;
    }

    const float x_sq = x_rad * x_rad;
    const float sin_x = ((SIN_X7 * x_sq + SIN_X5) * x_sq + SIN_X3) * x_sq * x_rad + x_rad;
    const float cos_x = ((COS_X8 * x_sq + COS_X6) * x_sq + COS_X4) * x_sq * x_sq - 0.5f * x_sq + 1.0f;

    if (middle_half) {
        sin_angle = cos_x;
        cos_angle = -sin_x;
    } else if (upper_quarter) {
        sin_angle = sin_x;
        cos_angle = -cos_x;
    } else {
        sin_angle = sin_x;
        cos_angle = cos_x;
    }
}
